"""Verify every scheduled tick row and summarize independent server processes offline."""
import argparse
import csv
import gzip
import json
import math
import re
import statistics
from functools import lru_cache
from pathlib import Path

from ticks215_runs import EXP,JOBS,WARM,SAMPLE,check,fixture,lab,sources,PROPS

PHASES=("ordered","priority","clock")
KEYS=("i,time,begin,work,injection,scheduled,cpu,alloc,heap,blocks,fluids,powered,"
      "order,blockQueue,fluidQueue,tasks,waves,fallback,replay,scopes").split(",")


def order(points):
    value=0
    for x,y,z in points:
        value=(value*1000003+(x<<38)+(z<<12)+(y&4095))%(1<<64)
    return value-(1<<64) if value>>63 else value


@lru_cache(None)
def expected(phase,r):
    if phase=="clock":
        bottom=[(32+i%16,4*(i//256),i//16%16) for i in range(1024)]
        top=[(x,y+1,z) for x,y,z in bottom]
        points={1:bottom,3:[p for pair in zip(top,bottom) for p in pair],5:top}.get(r,[])
        return len(points),0,1024*int(r in (3,5)),order(points),2048 if r in (1,2) else 1024
    def volume(y0,y1,wall):
        points=[(x,y,z) for bx in (0,16) for bz in (0,16) for y in range(y0,y1+1)
                for z in range(bz,bz+16) for x in range(bx,bx+16)
                if not wall or (0<x<31 and 0<z<31)]
        return points if phase=="ordered" else points[1::2]+points[::2]
    return 16384,3600,0,order(volume(-60,-45,False)+volume(-43,-40,True)),0


def verify(job,rows,w=WARM,n=SAMPLE):
    check(len(rows)==3*(w+n),"row count")
    for i,row in enumerate(rows):
        phase=PHASES[i//(w+n)]
        ref=expected(phase,i%(w+n)%6 if phase=="clock" else 0)
        label=f"{job} row {i}"
        check((row["i"],row["time"],row["scopes"])==(i,i+129,6),label+" time")
        check(tuple(row[k] for k in ("blocks","fluids","powered","order","blockQueue"))==ref,label+" callbacks")
        fifo=ref[0]+ref[1] if phase!="priority" else 0
        check((row["waves"],row["fallback"])==((fifo,8 if phase=="priority" else 0)
              if job.endswith("W") else (0,0)),label+" dispatch")
        check(row["fluidQueue"]==row["replay"]==0 and row["tasks"]>=0,label+" pending")
        check(0<row["scheduled"]<=row["work"]-row["injection"] and row["injection"]>=0 and
              row["alloc"]>0 and row["heap"]>0 and row["cpu"]>=0,label+" clocks")
        if i:
            check(row["begin"]>=rows[i-1]["begin"]+rows[i-1]["work"],label+" time reversal")


def load(root):
    meta=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    ref=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text(encoding="utf8"))
    check(all(meta[key]==ref[key] for key in ("bundle","mappings","libraries")),"game inputs")
    check((tuple(meta["jobs"]),meta["warm"],meta["sample"])==(JOBS,WARM,SAMPLE),"experiment plan")
    check(meta["sources"]==sources(),"source digests")
    check(meta["commands"]==list(fixture()) and meta["flags"]==lab.FLAGS and
          re.sub(r"server-port=\d+","server-port=0",meta["properties"])==PROPS,"fixture")
    check(re.fullmatch(r"[0-9a-f]{64}",meta["seed"]),"snapshot digest")
    check(meta["differential"]=="CHECK215 chunks=1333 levels=64 converted=1090 replayed=47545",
          "differential")
    artifacts={"seed.txt"}|{j+suffix for j in JOBS for suffix in (".csv.gz",".txt")}
    check(set(meta["outputs"])==artifacts and
          all(lab.digest(root/name)==meta["outputs"][name] for name in artifacts),"output digests")
    fills=re.findall(r"filled (\d+) block", (root/"seed.txt").read_text(encoding="utf8"))
    check(list(map(int,fills))==[16384,5120,3600]+[256]*4,"fixture placement")
    results={}
    for job in JOBS:
        marks=(root/(job+".txt")).read_text(encoding="utf8").splitlines()
        hooks=["HOOK215 "+s for s in ("root","scheduled","block","fluid")]
        if job.endswith("W"):
            hooks+=["HOOK215 heap()V","HOOK215 heap(Ljava/util/List;)V"]
        check(sorted(line for line in marks if line.startswith("HOOK215 "))==sorted(hooks)
              and f"FINISHED215 {3*(WARM+SAMPLE)}" in marks and "All dimensions are saved" in marks,"hooks "+job)
        with gzip.open(root/(job+".csv.gz"),"rt",encoding="ascii") as f:
            reader=csv.DictReader(f)
            check(reader.fieldnames==KEYS,"keys")
            rows=[{k:int(v) for k,v in row.items()} for row in reader]
        verify(job,rows)
        results[job]=rows
    return results


def quantile(values,p):
    return sorted(values)[math.ceil(p*len(values))-1]


def metrics(rows):
    def mean(key):
        return statistics.mean(row[key] for row in rows)
    times=[row["work"]/1000 for row in rows]
    gaps=[(b["begin"]-a["begin"]-a["work"])/1000 for a,b in zip(rows,rows[1:])]
    return dict(n=len(times),mean_us=mean("work")/1000,p50_us=quantile(times,.5),
        p95_us=quantile(times,.95),p99_us=quantile(times,.99),max_us=max(times),
        over_50ms=sum(t>50000 for t in times),enqueue_us=mean("injection")/1000,
        scheduled_us=mean("scheduled")/1000,cpu_us=mean("cpu")/1000,
        bytes=mean("alloc"),heap_max_MB=max(r["heap"] for r in rows)/1e6,
        gap_us=statistics.mean(gaps),gap_max_us=max(gaps),span_ms=(rows[-1]["begin"]-rows[0]["begin"])/1e6,
        max_tasks=max(r["tasks"] for r in rows),end_tasks=rows[-1]["tasks"],
        blocks=sum(r["blocks"] for r in rows),fluids=sum(r["fluids"] for r in rows),
        waves=sum(r["waves"] for r in rows),fallback=sum(r["fallback"] for r in rows))


def summarize(results):
    details=[]
    windows=[]
    pairs=[]
    for index,phase in enumerate(PHASES):
        values={}
        for job,rows in results.items():
            lo=index*(WARM+SAMPLE)
            stable=rows[lo+WARM:lo+WARM+SAMPLE]
            values[job]=metrics(stable)
            details.append(dict(phase=phase,job=job,part="warm",**metrics(rows[lo:lo+WARM])))
            details.append(dict(phase=phase,job=job,part="stable",**values[job]))
            for offset in range(0,SAMPLE,32):
                chunk=stable[offset:offset+32]
                a,b=chunk[0],chunk[-1]
                windows.append(dict(phase=phase,job=job,first=a["i"],last=b["i"],
                    work_ms=sum(r["work"] for r in chunk)/1e6,
                    elapsed_ms=(b["begin"]+b["work"]-a["begin"])/1e6,
                    blocks=sum(r["blocks"] for r in chunk),fluids=sum(r["fluids"] for r in chunk),
                    blockQueue=b["blockQueue"],tasks=b["tasks"]))
        for i in range(3):
            v,w=(values[str(i)+p] for p in "VW")
            pairs.append(dict(phase=phase,pair=i,V_us=v["mean_us"],W_us=w["mean_us"],
                delta_us=w["mean_us"]-v["mean_us"],delta_pct=100*(w["mean_us"]/v["mean_us"]-1),
                enqueue_us=w["enqueue_us"]-v["enqueue_us"],scheduled_us=w["scheduled_us"]-v["scheduled_us"],
                p99_us=w["p99_us"]-v["p99_us"],delta_bytes=w["bytes"]-v["bytes"]))
    return {"timing.csv":details,"capacity.csv":windows,"pairs.csv":pairs}


def write(tables,out):
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        with (out/name).open("w",newline="",encoding="utf8") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow({k:round(v,4) if isinstance(v,float) else v for k,v in row.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment",type=Path,nargs="?",default=EXP)
    p.add_argument("--runs",type=Path)
    p.add_argument("--out","--output",type=Path)
    args=p.parse_args()
    tables=summarize(load(args.runs or args.experiment/"runs"))
    if args.out:
        write(tables,args.out)
    print(f"215: {len(JOBS)} JVM, {len(tables['capacity.csv'])} windows")
