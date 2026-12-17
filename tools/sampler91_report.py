"""Recover historical blind spots and charge all measured resource calls to real time."""
import json
from statistics import mean,median

import sampler91_runs as d
from sampler91_runs import lab,check,h
from cross61_report import old,write,cli
from scale59_report import pressure,interval,prev,BUDGET
from marathon90_analysis import WINDOWS

HISTORY=(82,84,87,89,90)
MISSING=("cpu_ns","free_B","total_B","cpu_load_ppm","proc_load_ppm","gc_count","gc_ms")


def gaps(rows):
    buckets={"other":[],"boundary":[]}
    for a,b in zip(rows,rows[1:]):
        ns=b["begin_ns"]-a["begin_ns"]-a["wall_ns"]
        check(b["t"]==a["t"]+1 and ns>=0,"timeline")
        buckets["boundary" if b["t"]%40==0 else "other"].append(ns)
    return buckets


def summarize(values):
    return dict(n=len(values),min_ms=min(values)/1e6,median_ms=median(values)/1e6,
                max_ms=max(values)/1e6,over90=sum(t>90_000_000 for t in values))


def historical():
    grouped={}
    for exp in HISTORY:
        path=d.EXP.parent/str(exp)/"runs"
        m=json.loads((path/"manifest.json").read_text(encoding="utf8"))
        check(len(m["jobs"])==6,"historical processes")
        for job in m["jobs"]:
            file=path/(job+".csv.gz")
            check(lab.digest(file)==m["files"][file.name],"historical checksum")
            rows=[r for r in h.host.records(file) if r["phase"]==("full" if exp==90 else "top61440") and r["t"]>=0]
            length=360 if exp==90 else 120
            rows=rows[:length]
            check(len(rows)==length and rows[0]["t"]==0,"formal coverage")
            for kind,times in gaps(rows).items():
                for label in ([str(exp)] if exp==90 else [str(exp),"82+84+87+89"]):
                    grouped.setdefault((label,kind),[]).extend(times)
    return [dict(exp=k,kind=m,**summarize(times)) for (k,m),times in grouped.items()]


def probes(rows,gauges,on):
    check(len(gauges)==len(WINDOWS),"window count")
    for (lo,hi),g in zip(WINDOWS,gauges,strict=True):
        check((g["step"],g["tick"],g["size"],g["enabled"])==(hi-1,hi+59,61440,on),"pressure coordinates")
        a,b,c,e=(g[k] for k in ("begin_reset","end_reset","begin_finish","end_finish"))
        check(0<=a<=b<=rows[lo]["begin_ns"] and
              rows[hi-1]["begin_ns"]+rows[hi-1]["wall_ns"]<=c<=e,"clock bracket")
        if hi<len(rows):
            check(e<=rows[hi]["begin_ns"],"finish overrun")
        if on:
            interval(rows[lo:hi],g)
        else:
            check(all(g[k]==-1 for k in MISSING) and g["ns"]==c-b,"unexpected off-arm sample")


def derive(rows, gauges, enabled) -> list[dict]:
    check(enabled in (0, 1), 'enabled must be 0 or 1')
    check(len(rows) == 521, 'expected 521 rows')
    check(len(gauges) == 12, 'expected 12 gauges')
    steps = [row['step'] for row in rows]
    check(steps == list(range(521)), "non-contiguous steps")
    by_step = rows
    windows = {gauge['step']: gauge for gauge in gauges}
    check(len(windows) == len(gauges), 'duplicate gauge step')

    def gap_at(step):
        row = by_step[step]
        start = row['begin_ns'] + row['wall_ns']
        end = by_step[step + 1]['begin_ns']
        check(row['wall_ns'] >= 0 and start <= end,
              f'invalid post-step gap at {step}')
        return start, end

    result = []
    for step in range(160, 441, 40):
        check(step in windows and step + 40 in windows,
              f'missing window gauge at boundary {step}')
        start, end = gap_at(step)

        # Gauges are keyed by window end; reset belongs to the incoming window.
        outgoing, incoming = windows[step], windows[step + 40]
        fb, fe = outgoing['begin_finish'], outgoing['end_finish']
        rb, re = incoming['begin_reset'], incoming['end_reset']
        check(outgoing["enabled"]==incoming["enabled"]==enabled,"sampler status")
        check(start <= fb <= fe <= rb <= re <= end,
              f'finish/reset out of order or outside gap at {step}')
        gap_ns = end - start
        finish_ns, reset_ns = fe - fb, re - rb

        # Remove only wall time from each earlier same-phase delivery gap.
        prior_gaps = []
        for prior_step in range(step - 32, step, 8):
            prior_start, prior_end = gap_at(prior_step)
            prior_gaps.append(prior_end - prior_start)
        baseline_ns = median(prior_gaps)
        def span(s):
            return by_step[s+8]["begin_ns"] - by_step[s]["begin_ns"]

        previous = range(step-32, step, 8)
        result.append({
            'step': step,
            'gap_ns': gap_ns,
            'finish_ns': finish_ns,
            'reset_ns': reset_ns,
            'remainder_ns': gap_ns - finish_ns - reset_ns,
            'baseline_median_ns': baseline_ns,
            'gap_minus_baseline_ns': gap_ns - baseline_ns,
            'next_ordinary_wall_ns': sum(by_step[s]['wall_ns'] for s in range(step + 1, step + 8)),
            'boundary_tick_ns': by_step[step]['wall_ns'],
            'cycle_ns': span(step),
            'prior_cycle_ns': median(map(span, previous)),
            'prior_tick_ns': median(by_step[t]['wall_ns'] for t in previous),
            'next_sync_wall_ns': by_step[step + 8]['wall_ns'],
        })
    return result


def stage(rows,gauges,job):
    on=int(job[-1]=="P")
    probes(rows,gauges,on)
    edges=derive(rows,gauges,on)
    formal=rows[121:481]
    size=61440
    stats=prev.stats(formal)
    check(stats["made"]==45*size and rows[-1]["pending"]==0,"formal output")
    span=rows[481]["begin_ns"]-rows[121]["begin_ns"]
    work=sum(r["wall_ns"] for r in formal)
    check(span>=work,"negative slack")
    windows=[]
    for lo,hi in WINDOWS[2:11]:
        wall=sum(t["wall_ns"] for t in rows[lo:hi])
        elapsed=rows[hi]["begin_ns"]-rows[lo]["begin_ns"]
        outgoing,incoming=gauges[(hi-121)//40+1:(hi-121)//40+3]
        fb,fe=outgoing["begin_finish"],outgoing["end_finish"]
        rb,re=incoming["begin_reset"],incoming["end_reset"]
        check(rows[hi-1]["begin_ns"]+rows[hi-1]["wall_ns"]<=fb<=fe<=rb<=re<=rows[hi]["begin_ns"],"edge")
        charge=fe-fb+re-rb
        check(0<=charge<=elapsed-wall,"negative remainder")
        windows.append(dict(job=job,first=lo,last=hi-1,wall_ns=wall,span_ns=elapsed,charge_ns=charge,
                            other_ns=elapsed-wall-charge,over=int(wall>40*BUDGET),
                            charged_over=int(wall+charge>40*BUDGET),late=int(elapsed>40*BUDGET)))
    cost=sum(w["charge_ns"] for w in windows)
    check(sum(w["span_ns"] for w in windows)==span,"window partition")
    boundary=gaps(formal)["boundary"]
    check(boundary==[t["gap_ns"] for t in edges],"boundary audit")
    cut=sum(t["finish_ns"]+t["reset_ns"] for t in edges)
    info=dict(job=job,enabled=on,**stats,span_us=old.micro(span/360),items_sec=round(stats["made"]*1e9/span,1),
              cost_us=old.micro(cost/360),charged_us=old.micro((work+cost)/360),
              other_gap_us=old.micro((span-work-cost)/360),
              **{k:sum(t[k] for t in windows) for k in ("over","charged_over","late")},
              boundary_us=old.micro(median(boundary)),accounted_pct=round(cut*100/sum(boundary),4),
              after_us=old.micro(mean(t["next_ordinary_wall_ns"]/7 for t in edges)),
              next_sync_us=old.micro(mean(t["next_sync_wall_ns"] for t in edges)),
              cycle_us=old.micro(mean(t["cycle_ns"] for t in edges)),
              prior_cycle_us=old.micro(mean(t["prior_cycle_ns"] for t in edges)))
    return info,windows,[dict(job=job,**t) for t in edges]


def phase(job,rows,edges):
    # Re-anchor at the start of each of the eight internal closing ticks.
    # Reaching the next closing tick takes 40 start-to-start intervals.
    points=[e["step"] for e in edges]
    offsets=[]
    for offset in range(41):
        elapsed=[rows[t+offset]["begin_ns"]-rows[t]["begin_ns"] for t in points]
        offsets.append(dict(job=job,offset=offset,n=len(points),
            drift_us=old.micro(mean(elapsed)-offset*BUDGET),
            span_us=old.micro(mean(elapsed)),
            wall_us=old.micro(mean(rows[t+offset]["wall_ns"] for t in points)),
            gap_us=old.micro(mean(rows[t+offset+1]["begin_ns"]-rows[t+offset]["begin_ns"]
                                 -rows[t+offset]["wall_ns"] for t in points))))
    return offsets


def chart(offsets,edges,out):
    series={}
    for k in ["all",*map(str,range(len(d.ORDER)))]:
        series[k]={}
        for arm in "PC":
            jobs={j for j in d.JOBS if j[-1]==arm and (k=="all" or j.startswith(k))}
            gaps=[e["gap_ns"] for e in edges if e["job"] in jobs]
            samples=[t for t in offsets if t["job"] in jobs]
            check(len(samples)==41*len(jobs) and len(gaps)==8*len(jobs),"chart coverage")
            line=[round(mean(r["drift_us"] for r in samples if r["offset"]==i)/1000,6) for i in range(41)]
            series[k][arm]=dict(gap=median(gaps)/1e6,line=line)
    template=(d.EXP/"phase.html.in").read_text(encoding="utf8")
    check(template.count("__SERIES__")==1,"chart slot")
    html=template.replace("__SERIES__",json.dumps(series,separators=(",",":")))
    (out/"phase.html").write_text(html,encoding="utf8",newline="\n")


def report(root,out):
    folder=root/"runs"
    m=old.manifest(folder,[j+k for j in d.JOBS for k in (".csv.gz","-pressure.csv")])
    ref=json.loads((d.d.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==d.JOBS and m["sources"]==d.sources() and m["generated"]==d.hashes() and
          m["flags"]==lab.FLAGS and m["properties"]==lab.PROPS and
          m["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS},"driver")
    check(m["jars"]["P"]==m["jars"]["C"]!=m["jars"]["A"]==ref["jars"]["A"] and
          m["java"].split()==ref["java"].split(),"jar or java")
    stages=[]
    windows=[]
    edges=[]
    audit=[]
    samples={"P":[],"C":[]}
    offsets=[]
    for job in d.JOBS:
        raw=m["costs"][job]
        check([r[:2] for r in raw]==[[k,61440] for k in ("CERT60","RELEASE60")] and
              all(r[2]>0 for r in raw),"approval")
        rows=list(d.annotated(h.host.records(folder/(job+".csv.gz")),job))
        info,parts,bounds=stage(rows,pressure(folder/(job+"-pressure.csv")),job)
        stages.append(info)
        windows.extend(parts)
        edges.extend(bounds)
        offsets.extend(phase(job,rows,bounds))
        samples[job[-1]].extend(rows[121:481])
        audit.append(dict(job=job,**prev.chronological(rows)))
    pairs=[]
    for i in range(len(d.ORDER)):
        p,c=[next(t for t in stages if t["job"]==f"{i}A91{a}") for a in "PC"]
        pairs.append(dict(pair=i,order=d.ORDER[i],**{k:round(p[k]-c[k],3) for k in
                     ("mean_us","p99_us","cpu_us","alloc_B","over50","span_us","cost_us","charged_us",
                      "items_sec","boundary_us","after_us","next_sync_us","cycle_us","prior_cycle_us")}))
    summary=[]
    for arm,rows in samples.items():
        jobs=[j for j in stages if j["job"][-1]==arm]
        points=[e for e in edges if e["job"][-1]==arm]
        total=sum(t["gap_ns"] for t in points)
        covered=total-sum(t["remainder_ns"] for t in points)
        summary.append(dict(arm=arm,**prev.stats(rows),**summarize([e["gap_ns"] for e in points]),
                      **{k:round(mean(t[k] for t in jobs),3) for k in
                         ("span_us","items_sec","cost_us","charged_us","other_gap_us",
                          "after_us","next_sync_us","cycle_us","prior_cycle_us")},
                      **{k:sum(t[k] for t in jobs) for k in ("over","charged_over","late")},
                      **{k:median(t[k] for t in points) for k in ("finish_ns","reset_ns","remainder_ns","baseline_median_ns")},
                      accounted_pct=round(covered*100/total,4)))
    reference=historical()
    write(dict(summary=summary,pairs=pairs,stages=stages,boundaries=edges,windows=windows,
               history=reference,audit=audit,phase=offsets),out)
    chart(offsets,edges,out)


if __name__=="__main__":
    cli(report)
