"""Reconstruct observed hopper costs. Never subtract noisy timings from a different JVM."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

import guard49_report as stats
import hopper52_runs as h
from hopper52_runs import check,lab

PHASES=("idle","sparse","feed0","feed26")


def verify(root,jobs,stages,code,sources,files):
    meta=stats.manifest(root,files)
    check(meta["jobs"]==jobs and meta["sources"]==sources and
          meta["generated"]==hashlib.sha256(code.encode()).hexdigest(),"sources")
    ref=json.loads(h.base.OLD.read_text())
    check(meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and
          meta["java"].split()==ref["java"].split() and meta["jars"]["A"]==ref["jars"]["A"],"host")
    check(meta["plans"]=={k:list(map(list,stages(k))) for k in jobs},"plans")
    return meta


def read(root):
    names=[job+suffix for job in h.JOBS for suffix in (".csv.gz","-pull.csv.gz")]
    meta=verify(root,h.JOBS,h.plan,h.transform(),h.sources(),names)
    check(set(meta["jars"])=={"A",*h.HOOKS} and len(set(meta["jars"].values()))==4,"probes")
    data={}
    for job in h.JOBS:
        stages=h.plan(job)
        raw=h.annotated(h.host.records(root/(job+".csv.gz")),stages)
        details=h.host.records(root/(job+"-pull.csv.gz"))
        data[job]=list(h.diagnostics(raw,details,job[-1],stages))
    return data


def bucket(t):
    if not t["phase"].startswith("feed"):
        return "produce" if t["made"] else "steady"
    if t["added"]:
        return "refill"
    if t["made"]:
        return "drain"
    return "push" if t["step"]%16==8 else "cooldown"


def select(rows,phase,part="all"):
    return [t for t in rows if t["phase"]==phase and t["t"]>=0 and (part=="all" or bucket(t)==part)]


def summarize(rows):
    result=stats.summary(rows)
    debt=peak=0
    for r in rows:
        debt=max(0,debt+r["wall_ns"]-50_000_000)
        peak=max(peak,debt)
    result.update(debt_peak_us=peak/1000,debt_end_us=debt/1000,
                  spacing_us=round((rows[-1]["begin_ns"]-rows[0]["begin_ns"])/((len(rows)-1)*1000),3),
                  span_cpu_us=round((rows[-1]["cpu1"]-rows[0]["cpu0"])/(len(rows)*1000),3))
    return result


def processes(data):
    for job,source in data.items():
        if job[-1]=="C":
            continue
        for phase in PHASES:
            rows=select(source,phase)
            yield dict(job=job,mode=job[-1],phase=phase,first=rows[0]["tick"],last=rows[-1]["tick"],
                       **summarize(rows),**clock(rows))


def clock(rows):
    if not any(t["clocked"] for t in rows):
        return dict(span_us="",adjacent_us="",span_pct_of_blocks="",span_pct_of_tick="")
    total=sum(t["span_ns"] for t in rows)
    return dict(span_us=round(total/len(rows)/1000,3),
                adjacent_us=stats.micro(stats.avg(rows,"adjacent_ns")),
                span_pct_of_blocks=round(100*total/sum(t["blocks_ns"] for t in rows),3),
                span_pct_of_tick=round(100*total/sum(t["wall_ns"] for t in rows),3))


def paired(results):
    by={(t["job"],t["phase"]):t for t in results}
    for i,order in enumerate(h.ORDER):
        for phase in PHASES:
            a,b=[by[f"{i}A{k}",phase] for k in "LT"]
            yield dict(group=i,order=order,phase=phase,L_us=a["mean_us"],T_us=b["mean_us"],
                       probe_delta_us=round(b["mean_us"]-a["mean_us"],3),
                       blocks_delta_us=round(b["blocks_us"]-a["blocks_us"],3),
                       measured_us=b["span_us"],adjacent_us=b["adjacent_us"])


def by_slot(data):
    for job,rows in data.items():
        if job[-1]=="C":
            continue
        for part in ("all","refill","push","cooldown","drain"):
            a,b=[select(rows,phase,part) for phase in ("feed0","feed26")]
            check(len(a)==len(b)>0 and all(x["made"]==y["made"] and x["added"]==y["added"]
                  for x,y in zip(a,b,strict=True)),"slot input")
            yield dict(job=job,mode=job[-1],part=part,ticks=len(a),first_slot=0 if a[0]["tick"]<b[0]["tick"] else 26,
                       early_us=stats.micro(stats.avg(a,"wall_ns")),late_us=stats.micro(stats.avg(b,"wall_ns")),
                       **{k+"_diff_us":stats.micro(stats.avg(b,k+"_ns")-stats.avg(a,k+"_ns"))
                          for k in ("wall","blocks","span")},alloc_diff_B=round(stats.avg(b,"alloc_B")-stats.avg(a,"alloc_B"),2))


def local_control(data):
    # Post hoc diagnostic. Use both immediate cooldown neighbors; exclude the final drain.
    for job,rows in data.items():
        if job[-1]=="C":
            continue
        for phase in ("feed0","feed26"):
            part=select(rows,phase)
            for i,t in enumerate(part):
                if not t["added"]:
                    continue
                check(0<i<len(part)-1 and t["made"]==t["added"]==h.N,"pulse")
                sides=part[i-1],part[i+1]
                check(all(bucket(x)=="cooldown" and not x["made"] and not x["clocked"]
                          and abs(x["tick"]-t["tick"])==1 for x in sides),"neighbors")
                yield dict(job=job,phase=phase,tick=t["tick"],step=t["step"],
                           pulse_us=t["wall_ns"]/1000,sides_us=stats.micro(stats.avg(sides,"wall_ns")),
                           excess_us=stats.micro(t["wall_ns"]-stats.avg(sides,"wall_ns")),
                           blocks_excess_us=stats.micro(t["blocks_ns"]-stats.avg(sides,"blocks_ns")),
                           span_us=t["span_ns"]/1000 if job[-1]=="T" else "")


def summary(data):
    for mode in ("L","T"):
        subset=[r for job,rows in data.items() if job[-1]==mode for r in rows]
        for phase in PHASES:
            rows=select(subset,phase)
            check(len(rows)==4*96,"formal count")
            for part in ["all",*sorted(set(map(bucket,rows)))]:
                sample=select(rows,phase,part)
                yield dict(mode=mode,phase=phase,part=part,**stats.summary(sample),**clock(sample))


def counts(data):
    rows=data["cAC"]
    fields=("tickers","pulls","vanilla","simulated","hits","commit","moved","other","order_error")
    for phase in PHASES:
        part=select(rows,phase)
        for condition in ["all",*sorted(set(map(bucket,part)))]:
            sample=select(part,phase,condition)
            yield dict(phase=phase,part=condition,ticks=len(sample),
                       **{k:sum(t[k] for t in sample) for k in fields},
                       simulated_per_tick=round(stats.avg(sample,"simulated"),3))


def audit(data):
    for job,rows in data.items():
        for phase in PHASES:
            part=[r for r in rows if r["phase"]==phase]
            added=sum(t["added"] for t in part)
            total=sum(t["made"] for t in part)
            check(total==added+(1280 if phase=="sparse" else 0) and not part[-1]["pending"],"balance")
            yield dict(job=job,phase=phase,first=part[0]["tick"],last=part[-1]["tick"],direct=total-added,
                       via_hopper=added,made=total,peak=max(t["pending"] for t in part),pending=part[-1]["pending"],
                       slow=sum(t["wall_ns"]>50_000_000 for t in part))


def report(root,out):
    data=read(root/"runs")
    runs=list(processes(data))
    tables=dict(runs=runs,summary=summary(data),pairs=paired(runs),slots=by_slot(data),
                audit=audit(data),counts=counts(data),local=local_control(data))
    out.mkdir(parents=True,exist_ok=True)
    for name,table in tables.items():
        stats.write(out,name,list(table))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
