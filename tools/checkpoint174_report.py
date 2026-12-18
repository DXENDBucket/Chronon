"""Follow actual write callbacks. Separate the staged checkpoint, fixed series and charged fence."""
from collections import defaultdict
import csv
import gzip
import json
import math
from statistics import median
from unittest.mock import patch

import checkpoint174_runs as d
from terminal171_report import packed,prev,boundary,detail,audit,write,cli,check


def read(path):
    with gzip.open(path,"rt",encoding="ascii") as f:
        return [{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]


def validate(rows,requests,enc,n):
    last=rows[-1]
    check(len(rows)==1033 and len(requests)==last["completed"]==last["issued"],"write count")
    end=last["begin_ns"]+last["wall_ns"]
    fence=last["fence_begin"]
    check(last["begin_ns"]<=fence<fence+last["fence_ns"]<=end,"timed wait")
    target=[]
    seen=defaultdict(list)
    each=defaultdict(list)
    prev=0
    for i,r in enumerate(requests):
        k=r["step"]
        a,b,t=r["issue"],r["returned"],r["done"]
        check(0<=k<1033 and r["id"]==i and prev<=a<=b<=t<=fence+last["fence_ns"]
              and r["kind"] in (0,1,2,3),"completion")
        if r["enter"]:
            check(a<=r["enter"]<=r["file"]<=r["written"]<=r["exit"]<=t and
                  r["bytes"]>0 and 0<=r["crc"]<2**32,"file path")
        else:
            check(r["kind"]<2 and not any(r[key] for key in ("file","written","exit","bytes","crc")),
                  "missing store")
        prev=b
        each[k].append(r)
        if r["kind"]:
            target.append(r)
        if r["kind"]>=2:
            check((r["kind"]==2 and k==1023) or (r["kind"]==3 and 1024<=k<=1031),"stage")
            seen[k].append((r["x"],r["z"]))
    check(len(enc)==len(target)==last["target_done"],"target count")
    for req,cut in zip(target,enc):
        check(all(req[field]==cut[field] for field in ("step","x","z")) and cut["end_ns"]<=req["issue"]
              and (req["kind"]<2 or cut["inside"]==1),"target match")
    issued=0
    for k,r in enumerate(rows):
        lo,hi=r["begin_ns"],r["begin_ns"]+r["wall_ns"]
        issued+=len(each[k])
        check(issued==r["issued"] and all((rows[k-1]["begin_ns"]+rows[k-1]["wall_ns"] if k else 0)
              <=t["issue"]<=t["returned"]<=hi for t in each[k]),"issue time")
        page=n//8
        want=range(n) if k==1023 else range((k-1024)*page,(k-1023)*page) if 1024<=k<=1031 else ()
        check(seen[k]==[(i%4,i//4) for i in want] and r["forced"]==len(want),"schedule")
        check(0<=r["checkpoint_ns"]+r["prep_ns"]<=hi-lo and (r["checkpoint_ns"]>0)==bool(want)
              and (r["prep_ns"]>0)==(k==1023) and (r["fence_begin"]>0)==(k==1032),"stage clocks")
        if k==1023:
            check(r["completed"]==issued and r["target_done"]==r["target_issued"]
                  and max(v["done"] for v in requests[:issued])<=hi,"start clean")
        if k>=1024:
            check(r["encodes"]==len(want) and all(v["kind"]==3 for v in each[k]),"uncontrolled write")
    # Callbacks record their time before the two separate atomic counter increments.
    # Do not identify samples taken at different instants with a single atomic snapshot.
    check(all(t["done"]<=end for t in requests),"unpaid callback")


def operating(path,rows):
    with path.open(encoding="ascii") as f:
        readings=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
    check(all(set(r)=={"begin","end",*d.osmeter.NAMES} and r["end"]>=r["begin"] and
        all(math.isfinite(r[k]) and r[k]>=0 for k in d.osmeter.NAMES) for r in readings),"counters")
    check(all(a["end"]<=b["begin"] for a,b in zip(readings,readings[1:])),"OS clock")
    lo,hi=rows[0]["begin_ns"],rows[-1]["begin_ns"]+rows[-1]["wall_ns"]
    part=[b for a,b in zip(readings,readings[1:]) if a["begin"]<hi and b["end"]>=lo]
    check(part and part[-1]["end"]>=hi,"sampling coverage")
    return dict(samples=len(part),write_peak_MiB_s=max(t["write_Bps"] for t in part)/2**20,
        write_avg_MiB_s=sum(t["write_Bps"] for t in part)/len(part)/2**20,
        write_latency_peak_ms=max(t["wait_s"] for t in part)*1000,queue=max(t["disk_queue"] for t in part),
        page_reads_peak=max(t["page_reads_ps"] for t in part),pages_in_peak=max(t["pages_in_ps"] for t in part),
        min_avail_MiB=min(t["avail_MiB"] for t in part),sampler_peak_ms=max(t["end"]-t["begin"] for t in part)/1e6)


def coverage(fixed,start,elapsed):
    intervals=sorted((t["enter"],t["file"],t["written"],t["exit"]) for t in fixed)
    check(all(a[-1]<=b[0] for a,b in zip(intervals,intervals[1:])),"concurrent storage spans")
    portions=[sum(max(0,min(t[i+1],start+elapsed)-max(t[i],start)) for t in intervals)
              for i in range(3)]
    check(sum(portions)<=elapsed,"overlapping attribution")
    return dict(wait_ms=elapsed/1e6,prepare_ms=portions[0]/1e6,file_ms=portions[1]/1e6,
            close_ms=portions[2]/1e6,other_ms=(elapsed-sum(portions))/1e6,
            prep_pct=round(100*portions[0]/elapsed,3),file_pct=round(100*portions[1]/elapsed,3))


def analyze(out,j,c,rows,seq,enc,pauses,folder,n):
    detail(out,j,c,rows,seq,enc,pauses)
    path=folder/"requests"
    req=read(path/(j+".csv.gz"))
    validate(rows,req,enc,n)
    last=rows[-1]
    fence=last["fence_begin"]
    for r in rows[-10:]:
        out["terminal"].append(dict(**boundary(j,r),checkpoint_ms=r["checkpoint_ns"]/1e6,forced=r["forced"],
            initial_wait_ms=r["prep_ns"]/1e6,fence_ms=r["fence_ns"]/1e6,
            pending=r["target_issued"]-r["target_done"],payload=r["payload"]))
    fixed=[r for r in req if r["kind"]==3]
    for name,sample in (("all",req),("natural",[r for r in req if r["kind"]==1]),
                        ("pre",[r for r in req if r["kind"]==2]),("fixed",fixed)):
        latency=sorted((r["done"]-r["issue"])/1e6 for r in sample)
        out["future"].append(dict(job=j,part=name,count=len(sample),
            submit_ms=sum(r["returned"]-r["issue"] for r in sample)/1e6,
            p50_ms=median(latency),p95_ms=latency[(95*len(latency)-1)//100],max_ms=latency[-1],
            at_fence=sum(r["done"]>fence for r in sample),last_after_ms=max(0,max(r["done"] for r in sample)-fence)/1e6))
        physical=[r for r in sample if r["enter"]]
        check(physical,"empty writes")
        out["storage"].append(dict(job=j,part=name,physical=len(physical),paired=len(sample),
            bytes=sum(r["bytes"] for r in physical),
            **{key+"_ms":sum(r[end]-r[start] for r in physical)/1e6 for key,start,end in (
                ("to_storage","issue","enter"),("prepare","enter","file"),("file","file","written"),
                ("close","written","exit"),("notify","exit","done"))},
            max_notify_ms=max(r["done"]-r["exit"] for r in physical)/1e6))
    for k in range(1024,1032):
        wave=[r for r in fixed if r["step"]==k]
        out["batches"].append(dict(job=j,step=k,size=len(wave),outstanding=sum(r["done"]>fence for r in wave),
            first_ms=(wave[0]["issue"]-fence)/1e6,last_ms=(max(r["done"] for r in wave)-fence)/1e6,
            max_duration_ms=max(r["done"]-r["issue"] for r in wave)/1e6))
    out["waiting"].append(dict(job=j,**coverage(fixed,fence,last["fence_ns"])))
    final=max(fixed,key=lambda q:q["done"])
    out["critical"].append(dict(job=j,id=final["id"],step=final["step"],pending=last["fence_pending"],
        wait_ms=last["fence_ns"]/1e6,**{
          key+"_ms":(final[key]-fence)/1e6 for key in ("issue","enter","file","written","exit","done")}))
    for name,sample in (("formal",seq),("tail",rows[-9:]),("with_pre",rows[-10:]),("full",rows)):
        peak,end,recovery=packed.window(sample)
        out["totals"].append(dict(job=j,scope=name,**prev.stats(sample),**{
            key[:-3]+"_ms":sum(t[key] for t in sample)/1e6 for key in
            ("wall_ns","blocks_ns","dispatch_ns","encode_ns","checkpoint_ns","fence_ns","prep_ns")},
            forced=sum(t["forced"] for t in sample),encodes=sum(t["encodes"] for t in sample),
            payload=sum(t["payload"] for t in sample),pending=sample[-1]["fence_pending"],
            peak_lag_ms=peak/1e6,end_lag_ms=end/1e6,recovery=recovery,
            callbacks=sample[-1]["completed"],possible=sum(bool(t["possible"]) for t in sample)))
        out["os"].append(dict(job=j,scope=name,**operating(path/(j+"-os.csv"),sample)))


def report(root,out):
    data=defaultdict(list)
    for n in d.COUNTS:
        trial=d.Trial(n)
        folder=root/str(n)
        meta=json.loads((folder/"runs/manifest.json").read_text())
        check(set(meta["requests"])=={j+ext for j in trial.JOBS for ext in ("-os.csv",".csv.gz")}
              and meta["requests"]==d.lab.manifest(folder/"requests"),"trace digest")
        def observe(*args):
            analyze(*args,folder,n)
        with trial.LAYOUT(),d.wide.layout(),d.wide.old.rectangle(),patch.object(packed,"audit",audit):
            result=packed.tables(folder,trial,observe,False)
        for j in trial.JOBS:
            if not j.endswith("P"): continue
            def controlled(job):
                return [r for r in read(folder/"requests"/(job+".csv.gz")) if r["kind"]>=2]
            a,b=controlled(j),controlled(j[:-1]+"C")
            for kind in (2,3):
                pair=[(p,c) for p,c in zip(a,b) if p["kind"]==kind]
                check(len(pair)==n and all(all(p[k]==c[k] for k in ("step","kind","x","z","version"))
                      for p,c in pair),"version match")
                data["paired"].append(dict(pair=j[:-1],kind=kind,matched=n,
                    same_size=sum(p["bytes"]==c["bytes"] for p,c in pair),
                    same_crc=sum(p["crc"]==c["crc"] for p,c in pair),
                    P_B=sum(p["bytes"] for p,c in pair),C_B=sum(c["bytes"] for p,c in pair)))
        for key,values in result.items():
            data[key].extend(values)
    write(data,out)


if __name__=="__main__":
    cli(report)
