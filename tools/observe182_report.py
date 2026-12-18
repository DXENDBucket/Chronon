"""Validate every paid release, terminal slot and ordered port trace before pairing JVMs."""
import csv
from collections import defaultdict
from functools import lru_cache
import gzip
import math
import re
from statistics import mean,median

import observe182_runs as d
from cross61_report import old,cli,write,check
from foundry181_report import chunk,ledger,runtime,inventory,HEADER

SIZE=8192
WIDTH=(0,0,1,16,256,1024,4096,SIZE,SIZE,SIZE,SIZE,SIZE)
SCENES="warm host one sixteen tiny small medium empty cluster stride full foreign".split()
SUFFIX=[".txt","-gc.txt",".csv.gz",".bin",".dat"]


def read(file):
    with gzip.open(file,"rt",encoding="ascii") as fd:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(fd)]


@lru_cache(None)
def inputs(s):
    if s==8: return frozenset(range(512))
    if s==9: return frozenset(range(0,SIZE,16))
    if s==10: return frozenset(range(SIZE))
    return frozenset()


@lru_cache(None)
def checksum(width,prev,current,seed):
    h=0
    for i in range(width):
        give=int(i in inputs(prev) or (i==0 and seed!=0))
        take=-3 if i==0 and seed==2 else int(i in inputs(current))
        id=i or SIZE
        h=(h*1000003+31*(31*(31*id+give)+take)+int(take==1))&((1<<64)-1)
    return h if h<2**63 else h-2**64


def audit(rows,j):
    n=1000000 if j[1]=="L" else 100000000
    groups=1 if j[1]=="L" else 128
    check(len(rows)==3072 and rows[0]["time"]%8==0,"aligned sample")
    t=accepted=sent=elapsed=work=produced=0
    prev=-1
    for i,r in enumerate(rows):
        scene=i//256
        width=WIDTH[scene]
        due=bool(width and i%8==0)
        check(r["step"]==i+1 and r["time"]==rows[0]["time"]+i and r["active"]==width,"clock")
        check(elapsed<=r["begin"] and r["wall"]>0 and r["queue"]>=0 and
            all(r[k]>=0 for k in ("driver","host","clock","publish","world","cpu","alloc")) and
            sum(r[k] for k in ("driver","host","clock","publish","world"))<=r["wall"],"charge")
        elapsed=r["begin"]+r["wall"]
        offered=got=paid=h=visits=0
        if due:
            t+=1
            produced=sum(max(0,min(128,t-age)) for age in range(groups))*(n//groups)
            got=len(inputs(scene))
            offered=SIZE if i==11*256 else got
            paid=work+int(t<=128)
            work=got
            accepted+=got
            sent+=paid
            h=checksum(width,prev,scene,int(t<=128)+int(t<128))
            prev=scene
            visits=width
        check((r["production"],r["wave"])==(produced,min(t,127+groups)),"release")
        check((r["inserted"],r["taken"],r["sent"],r["admitted"],r["delivered"],r["work"])==
              (offered,got,paid,accepted,sent,work),"payment "+str(i+1))
        check(r["records"]==(max(1,work) if t else 0) and r["checks"]==visits and
              r["denied"]==0 and r["hash"]==h,"event "+str(i+1))
        fast=visits-got-int(due and t<128) if scene<11 and j[-1]=="S" else 0
        check(r["shortcuts"]==fast and r["reads"]>=27*(visits-fast-int(due and t<128)),"read count")
    check((accepted,sent,produced)==(294912,295040,128*n),"final")


def disk(folder,j):
    n=1000000 if j[1]=="L" else 100000000
    g=1 if n==1000000 else 128
    h,ids,overrides=ledger(folder/(j+".dat"))
    check(h==(SIZE,n,g,127+g,294912,295040) and ids[0]==SIZE and ids[1:]==tuple(range(1,SIZE))
          and overrides==(SIZE,-128,0),"cold ledger")
    entities=chunk(folder/(j+".bin"))
    total=0
    for i in range(SIZE):
        x,y,z=2+4*(i%4),i//64,(i//4)%16
        left=entities[x-1,y,z]
        right=entities[x+1,y,z]
        check(left[b"id"]==right[b"id"]==(8,b"minecraft:barrel") and
              inventory(left)=={26:("minecraft:stone",1)},"foreign")
        count=32*(1+int(i<512)+int(i%16==0))+128*(i==0)
        total+=count
        check(inventory(right)=={k:("minecraft:stone",min(64,count-64*k))
                                 for k in range((count+63)//64)},"receiver "+str(i))
    check(total==295040,"paid items")
    return dict(job=j,out=total,foreign=SIZE,physical=2*SIZE,lines=n,groups=g,
                region_B=(folder/(j+".bin")).stat().st_size,ledger_B=(folder/(j+".dat")).stat().st_size)


def summary(j,name,which,sample):
    clocks=sorted(x["wall"] for x in sample)
    n=len(sample)
    def cost(k): return round(mean(t[k] for t in sample)/1000,4)
    def pct(p): return clocks[math.ceil(n*p)-1]/1000
    debt=peak=0
    for r in sample:
        debt=max(0,debt+r["wall"]-50000000)
        peak=max(peak,debt)
    return dict(job=j,scene=name,part=which,n=n,mean_us=cost("wall"),p50_us=pct(.50),p95_us=pct(.95),p99_us=pct(.99),
        max_us=clocks[-1]/1000,over50=sum(t>50000000 for t in clocks),over50_pct=100*sum(t>50000000 for t in clocks)/n,
        **{k+"_us":cost(k) for k in ("cpu","host","driver","clock","world","publish")},
        alloc_B=round(mean(x["alloc"] for x in sample),2),peak_MiB=round(max(x["heap"] for x in sample)/2**20,2),
        queue=max(x["queue"] for x in sample),queue_end=sample[-1]["queue"],
        peak_debt_ms=peak/1e6,end_debt_ms=debt/1e6,
        **{k:sum(x[k] for x in sample) for k in ("checks","inserted","taken","sent","reads","shortcuts")})


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+ext for j in d.JOBS for ext in SUFFIX])
    runtime(meta)
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["snapshot"],"schedule")
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved" and
              "ports=8192 input=294912 output=295040 pending=0" in lines[6] and
              ("mode=scan " if j[-1]=="R" else "mode=empty ") in lines[6] and
              lines[7].startswith("Sprint completed"),"lifecycle")
        rows=read(path/(j+".csv.gz"))
        audit(rows,j)
        tables["disk"].append(disk(path,j))
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,pauses=len(pauses),total_ms=sum(pauses),max_ms=max(pauses,default=0),
            measured_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,wall_ms=sum(r["wall"] for r in rows)/1e6))
        for i,name in enumerate(SCENES):
            scene=rows[256*i:256*(i+1)]
            for part,sample in (("all",scene),("due",scene[::8]),("quiet",[v for k,v in enumerate(scene) if k%8])):
                r=summary(j,name,part,sample)
                tables["timing"].append(r)
                costs[j,name,part]=r
    for j in d.JOBS:
        if j[-1]!="R": continue
        for name in SCENES:
            for part in ("all","due","quiet"):
                a,b=(costs[j[:-1]+k,name,part] for k in "RS")
                check(all(a[k]==b[k] for k in ("n","checks","taken","sent","inserted")),"work")
                tables["pairs"].append(dict(pair=j[:-1],scene=name,part=part,first=min((j,j[:-1]+"S"),key=d.JOBS.index),
                    **{k:round(a[k]-b[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","world_us",
                                                       "driver_us","cpu_us","alloc_B","over50","reads")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
