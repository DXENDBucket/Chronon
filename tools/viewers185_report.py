"""Independent scalar projection, observer order, exact slot count and 50 ms debt."""
from collections import defaultdict
from functools import lru_cache
import json
import re
from statistics import mean

import viewers185_runs as d
from observe182_report import old,cli,write,check,read,runtime,HEADER,inventory,chunk,ledger,summary,SIZE,SUFFIX

FAN=(1,0,1,2,4,8,16,32)
MASK=2**64-1
# Each receiver has the same sequence as the line eight positions away.
FACTOR=sum(pow(31,8*i,1<<64) for i in range(SIZE//8))&MASK


def signed(x):
    return x if x<2**63 else x-2**64


@lru_cache(None)
def digest(pulse,fan):
    answer=0
    for view in range(fan):
        block=0
        for i in range(8):
            stock=(pulse+7-i)//8
            block=block*31+2*stock+int(stock>=(view%16)+1)
        answer=(answer*1000003+FACTOR*block+view)&MASK
    return signed(answer)


@lru_cache(None)
def ports(pulse):
    h=0
    for i in range(SIZE):
        take=int(pulse<127 and i%8==pulse%8)
        give=int(pulse>0 and i%8==(pulse-1)%8)
        h=(h*1000003+31*(31*(31*i+give)+take)+take)&MASK
    return signed(h)


def audit(rows,shared):
    check(len(rows)==1024 and rows[0]["time"]%8==0,"clock")
    tick0=rows[0]["time"]
    elapsed=0
    for i,r in enumerate(rows):
        fan=FAN[i//128]
        pulse=i//8
        due=i%8==0
        q=SIZE*(int(fan>0) if shared else fan)
        take=1024*int(pulse<127 and due)
        give=1024*int(pulse>0 and due)
        check(r["step"]==i+1 and r["time"]==tick0+i and r["active"]==SIZE and
              r["subscribers"]==fan and r["queries"]==q and r["queue"]>=0,"work")
        check(elapsed<=r["begin"] and r["wall"]>0 and all(r[k]>=0 for k in
              ("cpu","alloc","host","world","driver","clock","publish","view_ns")) and
              sum(r[k] for k in ("host","world","driver","clock","publish","view_ns"))<=r["wall"],"time")
        elapsed=r["begin"]+r["wall"]
        check((r["wave"],r["production"])==(pulse+1,(pulse+1)*100000000),"release")
        check((r["inserted"],r["taken"],r["sent"],r["admitted"],r["delivered"],r["work"],r["records"])==
              (take,take,give,min(127,pulse+1)*1024,pulse*1024,1024*(pulse<127),1024*(pulse<127)),"transfer")
        check(r["hash"]==(ports(pulse) if due else 0) and r["checks"]==SIZE*int(due)
              and r["denied"]==r["shortcuts"]==0,"commit")
        check(r["answer"]==digest(pulse,fan),"stale observation")
        check(r["reads"]==27*q+27*SIZE*int(due)+3*take+2*give,"extra slot read")


def disk(path,j):
    h,ids,cold=ledger(path/(j+".dat"))
    check(h==(SIZE,100000000,1,128,130048,130048) and ids==tuple(range(SIZE)) and not cold,"ledger")
    by=chunk(path/(j+".bin"))
    for i in range(SIZE):
        x,y,z=2+4*(i%4),i//64,(i//4)%16
        left,right=by[x-1,y,z],by[x+1,y,z]
        check(left[b"id"]==right[b"id"]==(8,b"minecraft:barrel") and not inventory(left),"source")
        check(inventory(right)=={0:("minecraft:stone",16-int(i%8==7))},"sinks")


def capacity(j,scene,rows):
    costs=[sum(t["wall"] for t in rows[k:k+32])/1e6 for k in range(0,128,32)]
    check(len(rows)==128,"window")
    return dict(job=j,scene=scene,**{f"block{k}_ms":cost for k,cost in enumerate(costs)},
                exceeded=sum(c>1600 for c in costs),sustained=int(min(costs)>1600))


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+k for j in d.JOBS for k in SUFFIX])
    runtime(meta)
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["snapshot"],"schedule")
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved" and
              "input=130048 output=130048 pending=0" in lines[6] and lines[6].endswith("production=12800000000")
              and lines[7].startswith("Sprint completed"),"runtime")
        rows=read(path/(j+".csv.gz"))
        audit(rows,j[-1]=="S")
        disk(path,j)
        gc=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,pause_ms=sum(gc),max_pause_ms=max(gc,default=0),
            span_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,region_B=(path/(j+".bin")).stat().st_size))
        for k,fan in enumerate(FAN):
            name=str(fan) if k else "warm"
            scan=rows[k*128:(k+1)*128]
            tables["capacity"].append(capacity(j,name,scan))
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[v for i,v in enumerate(scan) if i%8])):
                result=summary(j,name,part,sample)
                result.update(view_us=mean(t["view_ns"] for t in sample)/1000,
                              queries=sum(t["queries"] for t in sample),consumed=len(sample)*SIZE*fan)
                costs[j,name,part]=result
                tables["timing"].append(result)
    for i in range(3):
        for fan in FAN[1:]:
            for part in ("all","due","quiet"):
                a,b=[costs[str(i)+arm,str(fan),part] for arm in "RS"]
                check(all(a[k]==b[k] for k in ("checks","taken","sent","consumed","inserted")),"equivalence")
                tables["pairs"].append(dict(pair=i,scene=fan,part=part,**{k:round(a[k]-b[k],4)
                    for k in ("mean_us","p50_us","p95_us","p99_us","world_us","view_us","driver_us","cpu_us","alloc_B","over50")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
