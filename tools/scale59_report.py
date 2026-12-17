"""Check every output cycle, queue, operating-system interval and simulated 50 ms budget."""
import argparse
import csv
import json
from pathlib import Path
from statistics import mean

import scale59_runs as s
import deploy58_report as prev
from deploy58_report import old
from scale59_runs import h,check,lab

BUDGET=50_000_000


def metadata(folder,jobs,files,hashes,plan,arms):
    names=[j+suffix for j in jobs for suffix in (".csv.gz","-pressure.csv")]
    m=old.manifest(folder,names)
    ref=json.loads(s.base.OLD.read_text())
    check(m["jobs"]==jobs and m["sources"]==files and m["generated"]==hashes and
          m["flags"]==lab.FLAGS and m["properties"]==lab.PROPS,"driver")
    check(m["java"].split()==ref["java"].split() and m["jars"]["A"]==ref["jars"]["A"] and
          set(m["jars"])==set("A"+arms) and len(set(m["jars"].values()))==1+len(arms),"jars")
    check(m["plans"]=={j:list(map(list,plan(j))) for j in jobs},"plans")
    check(set(m["warnings"])==set(jobs) and
          all(t>=0 and ms//50==t for logs in m["warnings"].values() for ms,t in logs),"warning format")
    return m


def pressure(path):
    with path.open(encoding="utf8") as stream:
        return [{k:int(v) for k,v in t.items()} for t in csv.DictReader(stream)]


def read(folder,jobs,plan,annotate):
    data={}
    for j in jobs:
        ticks=h.host.records(folder/(j+".csv.gz"))
        rows=list(annotate(ticks,plan(j)))
        gauges=pressure(folder/(j+"-pressure.csv"))
        check(len(gauges)==len(plan(j))*4,"window count")
        data[j]=(rows,gauges)
    return data


def interval(rows,t):
    last=rows[-1]
    width=last["begin_ns"]+last["wall_ns"]-rows[0]["begin_ns"]
    check((t["tick"],t["step"],t["size"])==(last["tick"],last["step"],last["size"]),"sampling alignment")
    check(t["ns"]>=width>0 and t["cpu_ns"]>=0 and 0<=t["free_B"]<=t["total_B"] and
          t["total_B"]>0 and min(t["gc_count"],t["gc_ms"])>=0,"sampling bounds")
    for key in ("cpu_load_ppm","proc_load_ppm"):
        check(t[key]==-1_000_000 or 0<=t[key]<=1_000_000,"cpu load")


def debt(rows,start):
    cur=peak=start
    for r in rows:
        cur=max(0,cur+r["wall_ns"]-BUDGET)
        peak=max(peak,cur)
    return cur,peak


def classify(totals,start,end):
    check(len(totals)==3,"window length")
    if all(ns>40*BUDGET for ns in totals) and end>start:
        return "behind"
    if all(ns<=40*BUDGET for ns in totals) and end<=start:
        return "within"
    return "mixed"


def stage(job,rows,gauges):
    size=rows[0]["size"]
    check(len(rows)==184 and len(gauges)==4 and all(t["size"]==size for t in rows),"stage coverage")
    samples=rows[64:]
    windows=[]
    sums=[]
    balance=peak=0
    for no,(lo,hi) in enumerate([(0,64),(64,104),(104,144),(144,184)]):
        part=rows[lo:hi]
        t=gauges[no]
        interval(part,t)
        start=balance
        balance,maximum=debt(part,start)
        if no:
            peak=max(maximum,peak)
            sums.append(sum(x["wall_ns"] for x in part))
        else:
            initial=balance
        windows.append(dict(job=job,n=size,window=no,first_tick=part[0]["tick"],**prev.stats(part),
                      debt_start_us=old.micro(start),debt_peak_us=old.micro(maximum),debt_end_us=old.micro(balance),
                      end_pending=part[-1]["pending"],end_q=part[-1]["qout"],**t))
    info=prev.stats(samples)
    check(info["made"]==15*size and samples[-1]["pending"]==0,"formal delivery")
    formal=gauges[1:]
    elapsed=sum(t["ns"] for t in formal)
    whole=samples[-1]["begin_ns"]+samples[-1]["wall_ns"]-samples[0]["begin_ns"]
    stage_info=dict(job=job,n=size,status=classify(sums,initial,balance),
                    slow_windows=sum(t>40*BUDGET for t in sums),**info,
                    debt_start_us=old.micro(initial),debt_peak_us=old.micro(peak),debt_end_us=old.micro(balance),
                    end_q=samples[-1]["qout"],end_pending=samples[-1]["pending"],
                    process_cores=round(sum(t["cpu_ns"] for t in formal)/elapsed,3),
                    min_free_MiB=round(min(t["free_B"] for t in formal)/2**20,2),
                    collections=sum(t["gc_count"] for t in formal),gc_ms=sum(t["gc_ms"] for t in formal),
                    active_us=old.micro(sum(sums)/120),span_us=old.micro(whole/120),
                    observed_items_sec=round(info["made"]*1e9/whole,1))
    return stage_info,windows


def analyze(data):
    stages,windows,events,audit=[],[],[],[]
    pooled={}
    for job,(rows,gauges) in data.items():
        audit.append(dict(job=job,**prev.chronological(rows)))
        for k in range(len(rows)//184):
            segment=rows[k*184:k*184+184]
            info,raw=stage(job,segment,gauges[k*4:k*4+4])
            stages.append(info)
            windows.extend(raw)
            samples=segment[64:]
            pooled.setdefault((job[-1],info["n"]),[]).extend(samples)
            for label,cond in (("finish",True),("progress",False)):
                part=[t for t in samples if bool(t["made"])==cond]
                events.append(dict(job=job,n=info["n"],kind=label,**prev.stats(part)))
    summary=[]
    for (arm,n),rows in pooled.items():
        group=[t for t in stages if t["job"][-1]==arm and t["n"]==n]
        counts={x:sum(t["status"]==x for t in group) for x in ("within","mixed","behind")}
        summary.append(dict(arm=arm,n=n,processes=len(group),**counts,**prev.stats(rows),
            min_mean_us=min(t["mean_us"] for t in group),max_mean_us=max(t["mean_us"] for t in group),
            mean_span_us=round(mean(t["span_us"] for t in group),3),
            mean_end_debt_us=round(mean(t["debt_end_us"] for t in group),3),
            mean_gc_ms=round(mean(t["gc_ms"] for t in group),2)))
    return dict(summary=summary,stages=stages,windows=windows,events=events,audit=audit)


def report(root,out):
    path=root/"runs"
    metadata(path,s.JOBS,s.sources(),s.hashes(),s.plan,"P")
    data=read(path,s.JOBS,s.plan,s.annotated)
    tables=analyze(data)
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        old.write(out,name,rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
