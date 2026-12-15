"""Validate experiment 21 and reconstruct request latency, backlog and staged buffers."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
from statistics import fmean, median
from deadline_report import require, write
import pipeline_runs as q

SCENES=(32,40,-24,0)
MODES=("direct","one","two")


def read(path):
    with path.open(newline="") as stream:
        return [{k:v if k in ("digest","sync") else int(v) for k,v in row.items()}
                for row in csv.DictReader(stream)]


def order(f):
    for mode in range(3):
        yield 0,-1,mode
    for repeat in range(2):
        for j in range(4):
            i=(f+(j if repeat==0 else 3-j))%4
            for k in range(3):
                yield SCENES[i],repeat,(f+i+(k if repeat==0 else 2-k))%3


def check_sources(folder):
    q.prev.provenance(q.RAW)
    meta=json.loads((folder/"manifest.json").read_text())
    names=[f"{i}/{name}.csv" for i in range(4) for name in ("runs","timings")]
    require(meta["files"]=={name:q.lab.digest(folder/name) for name in names},"data drift")
    require(meta["sources"]==q.sources() and meta["java"]==json.loads(q.t.PREV.read_text())["java"]
            and meta["flags"]==q.lab.FLAGS and meta["properties"]==q.t.PROPS,"runtime drift")
    require(len(meta["checked"])==4,"reload count")
    for i,r in enumerate(meta["checked"]):
        require(r["fork"]==i and r["mode"]==i%3 and re.fullmatch("[0-9a-f]{64}",r["sha256"]),"reload")


def quantile(values,p):
    return sorted(values)[math.ceil(len(values)*p/100)-1]


def peak(rows,first,last,key=None):
    events=[]
    for r in rows:
        n=r[key] if key else 1
        events.extend([(r[first],n),(r[last],-n)])
    result=active=0
    for _,delta in sorted(events):
        active+=delta
        result=max(active,result)
    return result

def analyze(f,s,rows,trace):
    scene,mode=s["scene"],s["mode"]
    require(s["sync"]=="true" and min(s[k] for k in ("cpu","alloc","heap","close"))>=0,s)
    require(s["n"]==len(rows)==len(trace) and re.fullmatch("[0-9a-f]{64}",s["digest"]),s)
    prev_request=prev_done=0
    workers=set()
    for i,(r,(row,due,x,z)) in enumerate(zip(rows,trace)):
        require((r["id"],r["seq"],r["row"],r["x"],r["z"],r["due"])==
                (s["id"],i,row,x,z,due if scene else 0),"wrong replay")
        require(max(prev_request,r["due"])<=r["request"]<=r["begin"]<=r["ready"]<=r["commit"]
                <=r["leave"]<=r["done"]<=s["elapsed"] and prev_done<=r["commit"],r)
        require(0<r["zlib"]<=r["capacity"]-5 and (mode or prev_done<=r["begin"]),r)
        workers.add(r["worker"])
        prev_request,prev_done=r["request"],r["done"]
    require(len(workers)==max(1,mode),"worker count")
    lat=[r["done"]-r["request"] for r in rows]
    delays=[r["request"]-r["due"] for r in rows]
    batches=[]
    for i in range(12):
        subset=[r for r in rows if r["row"]==i]
        begin=subset[0]["request"]
        prior=[r for r in rows if r["row"]<i and r["done"]>begin]
        batches.append(dict(fork=f,id=s["id"],scene=scene,repeat=s["pass"],mode=mode,row=i,n=len(subset),
                            begin=begin,end=subset[-1]["done"],prior=len(prior),
                            age=begin-prior[0]["request"] if prior else 0,latency=subset[-1]["done"]-begin))
    stats=dict(fork=f,**s,peak=peak(rows,"request","done"),
               buffered=peak(rows,"ready","leave","capacity"),payload=sum(r["zlib"] for r in rows),
               mean=round(fmean(lat),2),p50=quantile(lat,50),p95=quantile(lat,95),p99=quantile(lat,99),
               over50=sum(t>50_000_000 for t in lat),lag95=quantile(delays,95),max_lag=max(delays),
               encode=sum(r["ready"]-r["begin"] for r in rows),
               file=sum(r["leave"]-r["commit"] for r in rows),
               wait=sum(r["commit"]-r["ready"] for r in rows),
               inversions=sum(a["ready"]>b["ready"] for a,b in zip(rows,rows[1:])),
               crossings=sum(b["prior"]>0 for b in batches),last_prior=batches[-1]["prior"],
               tail=rows[-1]["done"]-rows[-1]["request"],throughput=round(len(rows)*1e9/s["elapsed"],3))
    return stats,batches,lat


def measure(folder,f):
    path=folder/str(f)
    runs=read(path/"runs.csv")
    timing=read(path/"timings.csv")
    expected=list(order(f))
    require(len(runs)==len(expected) and len(timing)==sum(s["n"] for s in runs),"samples")
    start=0
    traces={scene:q.trace(f,scene) for scene in SCENES if scene}
    reference={}
    for i,(s,triple) in enumerate(zip(runs,expected)):
        require((s["id"],s["scene"],s["pass"],s["mode"])==(i,*triple),"run order")
        rows=timing[start:start+s["n"]]
        start+=s["n"]
        scene=s["scene"] or 40
        result=analyze(f,s,rows,traces[scene])
        fingerprint=s["digest"],tuple(r["zlib"] for r in rows)
        require(reference.setdefault(scene,fingerprint)==fingerprint,"payload drift")
        yield result


def report(folder,out):
    check_sources(folder)
    out.mkdir(parents=True,exist_ok=True)
    samples=[]
    batches=[]
    latency={(scene,m):[] for scene in SCENES for m in range(3)}
    for f in range(4):
        for stats,series,lat in measure(folder,f):
            samples.append(stats)
            batches.extend(series)
            if stats["pass"]>=0:
                latency[stats["scene"],stats["mode"]].extend(lat)
    summary=[]
    pairs=[]
    sensitivity=[]
    spikes=[]
    for f in range(4):
        timed=read(folder/str(f)/"timings.csv")
        for r in timed:
            if r["leave"]-r["commit"]>50_000_000 or r["ready"]-r["begin"]>50_000_000:
                spikes.append([f,r["id"],r["seq"],r["x"],r["z"],r["zlib"],
                               r["ready"]-r["begin"],r["leave"]-r["commit"]])
    write(out,"spikes.csv",["fork","id","seq","x","z","zlib","encode","file"],spikes)
    for scene in SCENES:
        group=[s for s in samples if s["scene"]==scene and s["pass"]>=0]
        for f in range(4):
            for rep in (0,1):
                a,b,c=sorted((s for s in group if s["fork"]==f and s["pass"]==rep),key=lambda s:s["mode"])
                pairs.append(dict(scene=scene,fork=f,repeat=rep,direct=a["elapsed"],one=b["elapsed"],
                                  two=c["elapsed"],saved_one=a["elapsed"]-b["elapsed"],
                                  saved_two=a["elapsed"]-c["elapsed"],second_thread=b["elapsed"]-c["elapsed"],
                                  with_close=a["elapsed"]+a["close"]-c["elapsed"]-c["close"],
                                  tail_direct=a["tail"],tail_one=b["tail"],tail_two=c["tail"]))
        # Drop each entire matched triplet in turn, with no outcome-based exclusion.
        group_pairs=pairs[-8:]
        for metric in ("saved_one","saved_two","second_thread","with_close"):
            diff=[p[metric] for p in group_pairs]
            loo=[fmean(diff[:i]+diff[i+1:]) for i in range(8)]
            sensitivity.append(dict(scene=scene,contrast=metric,wins=sum(x>0 for x in diff),
                                    median=median(diff),mean=fmean(diff),min_drop_one=round(min(loo),2),
                                    max_drop_one=round(max(loo),2)))
        for m in range(3):
            r=[s for s in group if s["mode"]==m]
            lat=latency[scene,m]
            agg=dict(scene=scene,mode=MODES[m],runs=len(r),requests=len(lat),
                     **{k:round(fmean(s[k] for s in r),2) for k in
                        ("elapsed","close","cpu","alloc","tail","payload","file","encode","last_prior")},
                     p50=quantile(lat,50),p95=quantile(lat,95),p99=quantile(lat,99),
                     mean=round(fmean(lat),2),over50_fraction=round(sum(t>50_000_000 for t in lat)/len(lat),7),
                     crossings=sum(s["crossings"] for s in r),peak=max(s["peak"] for s in r),
                     heap=max(s["heap"] for s in r),buffered=max(s["buffered"] for s in r),
                     throughput=round(len(lat)*1e9/sum(s["elapsed"] for s in r),2))
            summary.append(agg)
        print(scene, "elapsed ms",*[round(r["elapsed"]/1e6,2) for r in summary[-3:]],
              "two wins",sum(p["saved_two"]>0 for p in pairs[-8:]))
    for name,items in [("summary",summary),("batches",batches),("samples",samples),("pairs",pairs),
                       ("sensitivity",sensitivity)]:
        write(out,name+".csv",items[0].keys(),[r.values() for r in items])
    data=dict(samples=[s for s in samples if s["pass"]>=0],summary=summary)
    html=Path(__file__).with_name("pipeline_view.html").read_text(encoding="utf8")
    (out/"pipeline.html").write_text(html.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                     encoding="utf8",newline="\n")
    print("Verified",len(samples),"runs including warmup,",sum(s["n"] for s in samples),"writes")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
