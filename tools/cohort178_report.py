"""Audit each tick, the group map on disk and the cost at four distinct boundaries."""
from qa_pointer import sources_match
from collections import defaultdict
import csv
import gzip
import json
import math
import re
from statistics import mean,median

import cohort178_runs as d
from cross61_report import old,write,cli,check
from outlet177_report import decode,runtime,HEADER,stock,N

FIELDS="tick begin wall cpu alloc heap queue n age held changed made total advance storage host driver world active port sent".split()
# Generate the independent lane trajectory by pulling, moving and delivering at each due step.
PRODUCT=[stock(t)[-1] for t in range(1042)]


def oracle(t,local):
    count=min(t,128) if local else 100000
    late=max(0,t-(1 if local else 8))
    return (N-count)*PRODUCT[t]+count*PRODUCT[late]


def map_words(scene):
    if scene=="N": return ()
    if scene=="C": return (0,0,100000)
    mask=[0]*31250
    for i in range(0,N,10): mask[i//32]|=1<<(i%32)
    return (1,*mask)


def persisted(path,j):
    h,cold,mask=decode(path)
    local=j[1]=="N"
    t=1034 if local else 1041
    check(h[3:9]==(t,127 if local else 0,1 if local else 8,0,N*128,0),"state")
    check(cold==(tuple(v for i in range(127) for v in (i,1,0)) if local else ()),"sparse overrides")
    check(mask==map_words(j[1]),"membership")
    return dict(job=j,members=0 if local else 100000,local=len(cold)//3+int(local),
                head_B=4*len(h),cold_B=len(cold)*4,mask_B=4*len(mask),
                raw_B=len(gzip.decompress(path.read_bytes())),gzip_B=path.stat().st_size)


def audit(rows,j):
    vanilla=j.endswith("V")
    local=j.endswith("N")
    stop=1034 if local else 1041
    total=t=0
    times=[]
    prev=0
    for index,r in enumerate(rows):
        check(list(r)==FIELDS and r["tick"]==index and prev<=r["begin"] and r["wall"]>0,"clock")
        prev=r["begin"]+r["wall"]
        check(all(r[k]>=0 for k in ("cpu","alloc","heap","host","advance","driver","storage","world"))
              and sum(r[k] for k in ("host","advance","driver","storage","world"))<=r["wall"],"timing")
        check((r["queue"]==-1 if vanilla else r["queue"]>=0) and r["sent"]==0,"queue or debit")
        if not r["active"]:
            check((t==0 or t==stop) and r["age"]==t and r["n"]==(N if t else 0)
                  and not r["made"] and r["total"]==total and r["held"]==-1 and
                  r["port"] in ((0,-1) if t else (0,)),"inactive")
            continue
        t+=1
        check(not vanilla and t<=stop and r["age"]==t and r["active"]==1 and r["n"]==N,"shape")
        check((r["held"],r["changed"])==((t-1 if t<=128 else -1,min(t,128)) if local else (-1,0)) and
              (r["driver"]>0)==(local and t<=128),"holds")
        want=oracle(t,local)
        check((r["made"],r["total"])==(want-total,want),"delivery at "+str(t))
        total=want
        if r["port"]:
            check(r["port"]==-1 and t>=(18 if local else 25),"gate")
            times.append(t)
    check(len(rows)>=240,"idle coverage")
    if vanilla:
        check(not t,"bypass")
        return []
    check(t==stop and total==N*128 and times and times[0]<(26 if local else 33) and
          times==list(range(times[0],t+1,8)),"complete")
    active=[r for r in rows if r["active"]]
    check(active[0]["tick"]>=240,"warm up")
    return active


def summary(j,part,rows):
    w=sorted(r["wall"] for r in rows)
    n=len(w)
    def pct(p): return w[math.ceil(p*n)-1]/1000
    def avg(k): return mean(r[k] for r in rows)
    span=rows[-1]["begin"]+rows[-1]["wall"]-rows[0]["begin"]
    return dict(job=j,part=part,n=n,mean_us=round(mean(w)/1000,4),p50_us=pct(.5),p95_us=pct(.95),p99_us=pct(.99),
        max_us=w[-1]/1000,over50=sum(x>50000000 for x in w),over50_fraction=sum(x>50000000 for x in w)/n,
        cpu_us=round(avg("cpu")/1000,4),alloc_B=round(avg("alloc"),3),heap_max_MiB=round(max(r["heap"] for r in rows)/2**20,3),
        queue_max=max(r["queue"] for r in rows),queue_end=rows[-1]["queue"],
        **{k+"_us":round(avg(k)/1000,4) for k in ("host","world","advance","storage","driver")},
        other_us=round((mean(w)-sum(avg(k) for k in ("host","world","advance","storage","driver")))/1000,4),
        advance_p50_us=median(r["advance"] for r in rows)/1000,
        span_ms=span/1e6,units=sum(r["made"] for r in rows))


def load(path,j):
    with gzip.open(path/(j+".csv.gz"),"rt",encoding="ascii") as file:
        rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(file)]
    lines=(path/(j+".txt")).read_text().splitlines()
    check(lines[:5]==[l.removeprefix("LIVE ") for l in HEADER],"modules")
    live=audit(rows,j)
    if live:
        mode="scan" if j.endswith("R") else "pulse"
        check(any(l.startswith("complete ") and f"players=0 " in l and
                  f"mode={mode} lines=1000000 stacks=2 time={len(live)} " in l and
                  "made=128000000 sent=0 ready=128 retired=0 complete=true" in l for l in lines),"finished")
        for i in (0,1,100000):
            check(any(l==f"reply line={i} age=1033 Balance[reserve=0, supply=0, hopper=0, press=0, ready=128, sent=0]"
                      for l in lines),"lookup")
    else: check(len(lines)==5,"instrumented host")
    return rows,live


def report(root,out):
    path=root/"runs"
    names=[j+ext for j in d.JOBS for ext in (".txt","-gc.txt",".csv.gz",".dat") if ext!=".dat" or j[-1]!="V"]
    m=old.manifest(path,names)
    runtime(m)
    check(m["jobs"]==d.JOBS and sources_match(m["sources"],d.sources()) and m["snapshot"],"experiment")
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        rows,live=load(path,j)
        # GC uptime and tick offset have different origins. Do not label individual ticks.
        pauses=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,rows=len(rows),pauses=len(pauses),pause_ms=sum(pauses),
            max_pause_ms=max(pauses,default=0),max_gap_us=max((y["begin"]-x["begin"]-x["wall"])/1000
                for x,y in zip(rows,rows[1:]))))
        parts={"idle":rows[100:240]}
        if live:
            tables["disk"].append(persisted(path/(j+".dat"),j))
            parts.update(first=live[:1],early=live[1:128],stable=live[128:],active=live,
                         output=[r for r in live[128:] if r["made"]],quiet=[r for r in live[128:] if not r["made"]])
            for r in live:
                if r["age"] in (1,8,16,17,18,24,25,128,129,513,521,1025,1033,1034,1041):
                    tables["cuts"].append(dict(job=j,**r))
        for part,sample in parts.items():
            row=summary(j,part,sample)
            costs[j,part]=row
            tables["ticks"].append(row)
    for j in d.JOBS:
        if not j.endswith("R"): continue
        alt=j[:-1]+"P"
        for part in ("first","stable","active","output","quiet"):
            a,b=costs[j,part],costs[alt,part]
            check((a["n"],a["units"])==(b["n"],b["units"]),"paired work")
            tables["pairs"].append(dict(pair=j[:-1],part=part,first=min((j,alt),key=d.JOBS.index),
                **{k:round(a[k]-b[k],5) for k in ("mean_us","p50_us","p95_us","p99_us","advance_us","host_us",
                "storage_us","cpu_us","alloc_B")},speedup=round(a["mean_us"]/b["mean_us"],4)))
    import membership178
    tables["membership"].extend(membership178.audit(root/"lookup.json"))
    write(tables,out)


if __name__=="__main__":
    cli(report)
