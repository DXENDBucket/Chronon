"""Matched production depths, preserving the raw tails as well as diagnostic subsets."""
from statistics import mean,median
import depth122_runs as d
from depth122_budget import budgets,encoding_frontier
from depth122_visual import render
import batch107_report as prior
from native109_report import episodes
from cancel110_report import features,classify
from off92_report import write,cli,stats,check


def layers(rows,enabled):
    result=[]
    check(len(rows)==12297,"length")
    for r in rows:
        depth=max(0,(r["step"]//8-2)//64)
        if enabled:
            check(0<=r["prefix"]<=2*r["made"] and 0<=r["slots"]<=depth*r["prefix"],"prefix proof")
    for level in range(24):
        a=16+512*level
        part=rows[a:min(len(rows),a+512)]
        due=[r for r in part if r["made"]]
        clean=[r for r in due if not any(r[k] for k in ("added","possible","saves","encodes"))]
        expected=2*level*len(due)*61440
        check(len(due)==64 and sum(t["made"] for t in due)==64*61440 and clean,"layer coverage")
        result.append(dict(hint=enabled,full=level,step=a,deliveries=len(due),unmarked=len(clean),
             delivery_us=round(mean(r["wall_ns"] for r in due)/1e3,3),
             blocks_median_us=median(r["blocks_ns"] for r in clean)/1e3,
             blocks_mean_us=round(mean(r["blocks_ns"] for r in clean)/1e3,3),
             encoding_ms=round(sum(r["encode_ns"] for r in part)/1e6,3),
             encodes=sum(r["encodes"] for r in part),over=sum(r["wall_ns"]>50_000_000 for r in part),
             maximum_skips=expected,skipped=sum(r.get("slots",0) for r in due)))
    return result


def report(root,out):
    results=prior.tables(root,d)
    layers_data=[]
    comparison=[]
    resources=[]
    stages=[]
    windows=[]
    diagnostics={k:[] for k in ("strata","margins","autosaves","frontier")}
    for flag,folder,driver in ((0,d.prior.EXP,d.prior),(1,root,d)):
        (job,c,rows,clock,enc,gc,setup),=prior.read(folder,driver)
        prior.overlay(rows,enc,list(prior.clocks(clock,gc)))
        intervals=sorted((e["begin_ns"],e["end_ns"]) for e in enc if e["inside"])
        check(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),"overlapping encodes")
        debt=0
        for r in rows:
            debt=max(0,debt+r["wall_ns"]-50_000_000)
            r["debt"]=debt
        tails=classify(list(features(rows)))
        for name,subset in (("strata",tails["summary"]),("margins",tails["margins"]),
                            ("autosaves",episodes(rows,121,12281,80)["summary"])):
            diagnostics[name].extend(dict(hint=flag,**r) for r in subset)
        layers_data+=layers(rows,flag)
        check(sum(r["saves"] for r in rows)==2 and rows[-1]["completed"]==rows[-1]["issued"],"coverage")
        formal=rows[121:12281]
        for name,part in (("all",formal),("ordinary",[r for r in formal if not r["made"]]),
                          ("delivery",[r for r in formal if r["made"]])):
            diagnostics["frontier"].extend(dict(hint=flag,subset=name,**item)
                                            for item in encoding_frontier(part))
        stage,rolls,_=prior.measure(job,rows,c[0],121,12281,setup)
        stages.append(stage)
        windows.append(rolls)
        resources.extend(dict(hint=flag,**row) for row in budgets(formal))
        for name,sub in (("all",formal),("first",formal[:6080]),("second",formal[6080:])):
            comparison.append(dict(hint=flag,period=name,**stats(sub),encoded=sum(r["encodes"] for r in sub),
                            encode_ms=round(sum(r["encode_ns"] for r in sub)/1e6,3)))
    write(dict(**results,**diagnostics,layers=layers_data,comparison=comparison,budgets=resources),out)
    (out/"latency.html").write_text(render(stages,windows,layers_data),encoding="utf8",newline="\n")


if __name__=="__main__":
    cli(report)
