"""Validate every scheduled delivery. Keep service, sampling and real cadence separate."""
import json
from statistics import mean,median

import off92_runs as d
import sampler91_report as guard
from scale59_report import pressure,prev,old,BUDGET,check
from cross61_report import cli,write

LO,HI=121,481


def read(root,driver=d):
    path=root/"runs"
    jobs=driver.JOBS
    m=old.manifest(path,[j+k for j in jobs for k in (".csv.gz","-pressure.csv")])
    ref=json.loads((d.prior.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==jobs and m["sources"]==driver.sources() and m["generated"]==driver.hashes() and
          m["flags"]==d.lab.FLAGS and m["properties"]==d.lab.PROPS and
          m["plans"]=={j:list(map(list,driver.plan(j))) for j in jobs},"driver")
    check(m["jars"]["A"]==ref["jars"]["A"] and m["java"].split()==ref["java"].split(),"host")
    check(set(m["costs"])==set(m["warnings"])==set(jobs),"jobs")
    return m,{j:(list(driver.annotated(d.h.host.records(path/(j+".csv.gz")),j)),
                 pressure(path/(j+"-pressure.csv"))) for j in jobs}


def charge(m,j,size,active):
    raw=m["costs"][j]
    want=[["CERT60",size],["RELEASE60",size]] if active else []
    check([r[:2] for r in raw]==want and all(r[2]>0 for r in raw),"setup")
    return sum(r[2] for r in raw)


def stats(rows):
    info=prev.stats(rows)
    finish=[t for t in rows if t["made"]]
    ordinary=[t for t in rows if not t["made"]]
    for name,sample in (("delivery",finish),("advance",ordinary)):
        part=prev.stats(sample)
        info.update({name+"_"+k:part[k] for k in ("mean_us","p99_us","over50","alloc_B")})
    return info


def measure(job,rows,size,start,stop,setup=0):
    check(0<start<stop<len(rows) and start%8==stop%8==1 and (stop-start)%40==0,"phase")
    count=stop-start
    formal=rows[start:stop]
    check(all(t["made"]==size*int((i+1)%8==0) for i,t in enumerate(formal)),"cadence")
    timestamps=[r["begin_ns"] for r in rows]
    balances=[0]
    for i,t in enumerate(rows):
        if i:
            check(timestamps[i]>=timestamps[i-1]+rows[i-1]["wall_ns"],"overlap")
        balances.append(max(0,balances[-1]+t["wall_ns"]-BUDGET))
    windows=[]
    streak=longest=0
    for begin in range(start,stop,40):
        end=begin+40
        sample=rows[begin:end]
        wall=sum(r["wall_ns"] for r in sample)
        span=timestamps[end]-timestamps[begin]
        streak=streak+1 if wall>40*BUDGET else 0
        longest=max(longest,streak)
        windows.append(dict(job=job,step=begin,wall_ns=wall,span_ns=span,over=int(streak>0),
                            debt_end_us=old.micro(balances[end]),**prev.stats(sample)))
    cycles=[]
    for k in range(start+7,stop,8):
        wall=sum(r["wall_ns"] for r in rows[k:k+8])
        gap=timestamps[k+1]-timestamps[k]-rows[k]["wall_ns"]
        cycles.append(dict(job=job,step=k,boundary=int((k+1-start)%40==0),gap_ns=gap,
                           wall_ns=wall,over=int(wall>8*BUDGET),span_ns=timestamps[k+8]-timestamps[k],
                           debt_end_us=old.micro(balances[k+8]),uncleared=int(balances[k+8]>0)))
    edges=[r["gap_ns"] for r in cycles[:-1] if r["boundary"]]
    span=timestamps[stop]-timestamps[start]
    check(sum(w["span_ns"] for w in windows)==span and len(edges)==len(windows)-1,"span")
    info=stats(formal)
    check(info["made"]==size*count//8,"production")
    info.update(span_us=old.micro(span/count),items_sec=round(info["made"]*1e9/span,2),
                gap_us=old.micro(median(edges)),max_gap_us=old.micro(max(edges)),
                long_gaps=sum(x>90_000_000 for x in edges),cost_us=old.micro(setup/count),
                slow=sum(w["over"] for w in windows),longest=longest,
                cycle_over=sum(t["over"] for t in cycles),carry=sum(t["uncleared"] for t in cycles),
                debt_start_us=old.micro(balances[start]),debt_end_us=old.micro(balances[stop]),
                strict=int(not longest and balances[stop]<=balances[start]))
    return dict(job=job,**info),windows,cycles


def analyze(m,data,size=61440,enabled="C",check_probe=True):
    stages,windows,cycles,audit=[],[],[],[]
    samples={}
    for job,(rows,gauges) in data.items():
        if check_probe:
            guard.probes(rows,gauges,0)
            guard.derive(rows,gauges,0)
        cost=charge(m,job,size,job[-1] in enabled)
        stage,w,c=measure(job,rows,size,LO,HI,cost)
        stages.append(stage)
        windows.extend(w)
        cycles.extend(c)
        samples.setdefault(job[-1],[]).extend(rows[LO:HI])
        check(rows[-1]["pending"]==0 and rows[HI-1]["pending"]==5*size,"audit")
        audit.append(dict(job=job,**prev.chronological(rows)))
    summary=[]
    for arm,subset in samples.items():
        group=[t for t in stages if t["job"][-1]==arm]
        summary.append(dict(arm=arm,**stats(subset),
          **{k:sum(t[k] for t in group) for k in ("long_gaps","slow","cycle_over","carry","strict")},
          **{k:round(mean(t[k] for t in group),3) for k in ("span_us","items_sec","cost_us")},
          max_gap_us=max(t["max_gap_us"] for t in group)))
    pairs=[]
    for i in sorted({t["job"].split("A")[0] for t in stages}):
        p,c=[next(t for t in stages if t["job"].startswith(i+"A") and t["job"][-1]==a) for a in "PC"]
        pairs.append(dict(group=i,net_us=round(p["mean_us"]-c["mean_us"]+p["cost_us"]-c["cost_us"],3),
                     **{k:round(p[k]-c[k],3) for k in ("mean_us","p99_us","delivery_mean_us",
                        "advance_mean_us","cpu_us","alloc_B","span_us","over50")}))
    return dict(summary=summary,stages=stages,windows=windows,cycles=cycles,audit=audit,pairs=pairs)


def report(root,out):
    meta,data=read(root)
    ref=json.loads((d.prior.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]!=meta["jars"]["C"]==ref["jars"]["C"],"candidate jar")
    write(analyze(meta,data),out)


if __name__=="__main__":
    cli(report)
