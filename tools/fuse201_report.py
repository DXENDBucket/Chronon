"""Reconstruct every delivered threshold, crossed write barrier and cold-load suffix without Java."""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import math
import re
from statistics import mean,median
from unittest.mock import patch

import fan199_report as host
from island196_report import image
import fuse201_measure as d
import owner193_report as owner
from owner193_report import compare,checkpoint,old,check,read,runtime,capacity,write,cli,MASK,SIZE,SUFFIX,signed

FANS=host.d.FANS
STAGES=host.STAGES
BLOCK=128
END=1024
FIELDS=owner.FIELDS+("crc",)
PREFIX=tuple("v"+str(i) for i in range(18))
MODULUS=1<<64


@lru_cache(None)
def prefix(pulse,fan):
    """Independently concatenate 1024 identical 8-lane blocks, then change just two positions."""
    def unit(q,t): return 2*q+(q>=t)
    q=[(pulse+7-i)//8 for i in range(8)]
    values=[]
    for v in range(min(18,fan)):
        threshold=1+v%16
        block=0
        for n in q:
            block=31*block+unit(n,threshold)
        full=0
        for _ in range(SIZE//8):
            full=(full*31**8+block)&MASK
        if v==1:
            for i,delta in enumerate((-1,1)):
                diff=unit(q[i]+delta,threshold)-unit(q[i],threshold)
                full+=diff*pow(31,SIZE-i-1,MODULUS)
        values.append(signed(full&MASK))
    return tuple(values+[0]*(18-len(values)))


def witnesses(tables):
    driver=host.d
    path=driver.EXP/"runs"
    meta=old.manifest(path,[j+k for j in driver.JOBS for k in SUFFIX])
    runtime(meta)
    check(meta["sources"]==driver.sources() and meta["jobs"]==driver.JOBS and meta["snapshot"],"199 provenance")
    reference=None
    with patch.multiple(host.ref,FANS=FANS,MOVES=driver.MOVES,expected=host.expected):
        for j in driver.JOBS:
            rows=read(path/(j+".csv.gz"))
            host.audit(rows,j)
            host.ref.disk(path,j)
            if reference is None: reference=rows
            compare(reference,rows,j,FIELDS)
            for k,scene in enumerate(STAGES):
                batch=rows[k*BLOCK:(k+1)*BLOCK]
                tables["hosts"].append(dict(job=j,scene=scene,n=BLOCK,
                    mean_us=round(mean(t["wall"] for t in batch)/1000,4),
                    view_us=round(mean(t["view_ns"] for t in batch)/1000,4),
                    over50=sum(t["wall"]>50000000 for t in batch),readers=FANS[k]))
    return reference


def audit(rows,mode,start):
    check(len(rows)==END-start and mode in ("L","J","D"),"shape")
    end=0
    for i,r in enumerate(rows,start):
        fan=FANS[i//BLOCK]
        opaque=i>=7*BLOCK
        refresh=int(mode=="D")*(int(i==start)+2*int(opaque))
        folds=0 if mode=="D" else 1 if fan==1 else {"L":50,"J":18}[mode]
        check(r["step"]==i+1 and r["begin"]>=end and
              r["wall"]>=r["move_ns"]+r["view_ns"]+r["verify_ns"] and
              min(r["move_ns"],r["view_ns"],r["verify_ns"])>=0,"time")
        end=r["begin"]+r["wall"]
        check((r["callbacks"],r["subscribers"],r["folds"],r["refreshes"],r["visits"])==
              (fan,fan,folds,refresh,SIZE*(folds+refresh)),"work")
        check(tuple(r[f] for f in PREFIX)==prefix(i//8,fan),f"reader result at {i+1}")
        check(r["intermediate"]==r["v1"] and (fan==1 or r["v1"]!=r["v17"]),"transient")
        check((r["materialized"],r["validated"],r["expanded"],r["queries"],r["alias"])==
              (2*owner.WORDS*opaque,2*owner.WORDS*opaque,0,0,0),"opaque")
        check(r["probes"]==2*(r["sent"]+r["edits"]) and r["storage_B"]==9*SIZE+4*owner.WORDS*opaque,"owner")
        check(r["checksum"]==image(i//8),"ledger")


def contract(path):
    lines=(path/"contract.txt").read_text().splitlines()
    check(len(lines)==2 and lines[0]=="scalar=64 orderedEffects=262144 incorrectTerminal=R nestedRejected=2",
          "effect fallback")
    def answer(change):
        h=0
        for i in range(SIZE):
            h=(h*31+2*(2+i%25+int(change and i==7))+1)&MASK
        return signed(h)
    check(lines[1]==f"aliasBefore={answer(False)} stale={answer(False)} afterRevoke={answer(True)}","alias")


def plan(path,j):
    mode=j[-1]
    lines=(path/(j+"-plan.txt")).read_text().splitlines()
    check(len(lines)==5 and lines[0]==f"requested={mode} effective={mode} slots=48","plan")
    for index,name in enumerate(("meter","display","watch")):
        check(lines[index+1]==f"Query[id={name}, order={index}, read=PLAIN_STONE_ASCENDING, "
              f"fold=ORDERED_THRESHOLD_31, result=TERMINAL, thresholds={list(range(1,17))}] detail=false","query")
    check(lines[-1]=="RoundTrip[id=transfer, from=0, to=1, afterReader=0, restoreAfter=1]","barrier")


def timing(job,k,part,cost):
    times=sorted(t["wall"] for t in part)
    def pct(p): return times[math.ceil(len(times)*p)-1]/1000
    def total(key): return sum(t[key] for t in part)
    def avg(key): return round(total(key)/BLOCK/1000,4)
    gaps=[b["begin"]-a["begin"]-a["wall"] for a,b in zip(part,part[1:])]
    span=sum(times)+sum(gaps)
    check(len(part)==BLOCK and cost["stage"]==k and min(gaps)>=0 and sum(times)>0 and
          min(cost["cpu"],cost["alloc"])>=0 and min(cost["heap"],cost["setup"],cost["load"])>0,"cost")
    return dict(job=job,scene=STAGES[k],n=BLOCK,mean_us=avg("wall"),p50_us=pct(.50),p95_us=pct(.95),
                p99_us=pct(.99),max_us=max(times)/1000,span_us=round(span/BLOCK/1000,4),
                max_gap_us=max(gaps)/1000,over50=sum(n>50000000 for n in times),
                over50_pct=100*sum(n>50000000 for n in times)/BLOCK,move_us=avg("move_ns"),
                view_us=avg("view_ns"),verify_us=avg("verify_ns"),cpu_us=round(cost["cpu"]/BLOCK/1000,4),
                alloc_B=round(cost["alloc"]/BLOCK,3),heap_end_MiB=round(cost["heap"]/2**20,4),
                freeze_us=cost["freeze"]/1000,**{key:total(key) for key in
                    ("checks","sent","taken","edits","callbacks","folds","refreshes","visits")})


def report(root,out):
    path=root/"runs"
    jobs=d.JOBS+list(d.RESUME)
    files=[j+suffix for j in jobs for suffix in (".csv.gz","-gc.txt","-plan.txt","-cost.csv","-1024.bin.gz")]
    meta=old.manifest(path,files+["contract.txt"]+[j+"-512.bin.gz" for j in d.JOBS])
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["restarts"]==d.RESUME and
          meta["flags"]==d.FLAGS and meta["warmups"]==2 and 'version "21.' in meta["java"] and
          set(meta["jars"])=={n+".jar" for n in d.spi.MODS} and len(set(meta["jars"].values()))==4,"provenance")
    contract(path)
    tables=defaultdict(list)
    reference=witnesses(tables)
    costs={}
    for j in jobs:
        plan(path,j)
        start=512 if j in d.RESUME else 0
        rows=read(path/(j+".csv.gz"))
        compare(reference[start:],rows,j,FIELDS)
        audit(rows,j[-1],start)
        for step in (512,1024):
            if start>=step: continue
            check(gzip.decompress((path/f"{j}-{step}.bin.gz").read_bytes())==checkpoint(step,"B"),"cold snapshot")
        with (path/(j+"-cost.csv")).open(encoding="ascii",newline="") as f:
            charges=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        check(len(charges)==len(FANS)-start//BLOCK and len({(r["load"],r["setup"]) for r in charges})==1,
              "counter coverage")
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["verified"].append(dict(job=j,source=d.RESUME.get(j,"empty"),start=start+1,n=len(rows),
              fields=len(FIELDS),callbacks=sum(r["callbacks"] for r in rows),edits=sum(r["edits"] for r in rows),
              first_delivery=rows[0]["sent"],new_deliveries=sum(r["sent"] for r in rows),
              load_us=charges[0]["load"]/1000,setup_us=charges[0]["setup"]/1000,
              pauses=len(pauses),pause_ms=round(sum(pauses),4)))
        for c in charges:
            k=c["stage"]
            part=rows[k*BLOCK-start:(k+1)*BLOCK-start]
            x=timing(j,k,part,c)
            if start: tables["cold"].append(x)
            else:
                tables["timing"].append(x)
                tables["capacity"].append(capacity(j,STAGES[k],part))
                costs[j,k]=x
    for k,name in enumerate(STAGES):
        summary=dict(scene=name,readers=FANS[k])
        for mode in "LJD":
            data=[costs[str(i)+mode,k] for i in range(3)]
            means=[r["mean_us"] for r in data]
            summary[mode+"_min_us"]=min(means)
            summary[mode+"_median_us"]=median(means)
            summary[mode+"_max_us"]=max(means)
        for contrast in ("LJ","JD","LD"):
            win=0
            for p in range(3):
                a,b=[costs[str(p)+mode,k] for mode in contrast]
                check(all(a[key]==b[key] for key in ("checks","taken","sent","edits","callbacks")),"payload")
                win+=a["mean_us"]>b["mean_us"]
                tables["pairs"].append(dict(pair=p,scene=name,contrast=contrast,
                    **{key:round(a[key]-b[key],4) for key in
                       ("mean_us","p50_us","p95_us","p99_us","move_us","view_us","alloc_B","cpu_us")}))
            summary[contrast[1]+"_faster_than_"+contrast[0]]=win
        tables["overview"].append(summary)
    write(tables,out)


if __name__=="__main__":
    cli(report)
