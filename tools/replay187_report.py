"""Verify the standalone host against both JVM server archives and an external-writer oracle."""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import math
import re
from statistics import mean,median
import struct

import direct186_runs
import replay187_runs as d
import replay187_reverse as mirror
from foundry181_report import nbt,crc32c
import viewers185_report as ref
from viewers185_report import old,cli,write,check,read,runtime,inventory,chunk,capacity,SIZE,MASK,signed

BLOCK=128
CUT=1024
FAN=ref.FAN+(0,1,2,2,2,32,32)
SCENES=("warm","0","1","2","4","8","16","32",
        "no_reader","one_reader","cluster","stride","full","many","churn")
FIELDS=("step","wave","production","inserted","taken","sent","admitted","delivered",
        "work","records","checks","hash","subscribers","answer")
FINAL=127*(SIZE//8)


@lru_cache(None)
def dry_pulse():
    h=0
    for i in range(SIZE):
        h=(h*1000003+31**3*i)&MASK
    return signed(h)


def compare(expected,rows,j):
    check(len(rows)==len(expected)==CUT,"trace length")
    for t,(a,b) in enumerate(zip(expected,rows),1):
        for field in FIELDS:
            if a[field]!=b[field]:
                raise ValueError(f"{j} tick {t} {field}: {a[field]} != {b[field]}")


@lru_cache(None)
def image(wave):
    # The paid lanes are disjoint from the rotating physical routes.
    active=list(range((wave-1)%8,SIZE,8)) if wave<128 else []
    header=struct.pack(">5i2qi",0x43480401,SIZE,100000000,1,wave,min(wave,127)*1024,
                       (wave-1)*1024,len(active))
    lanes=struct.pack(">"+str(SIZE)+"i",*range(SIZE))
    overrides=b"".join(struct.pack(">3i",i,1,1) for i in active)
    data=header+lanes+overrides
    return data+crc32c(data).to_bytes(4,"big")


@lru_cache(None)
def external(stage,parity):
    """Recreate every output value from addresses and hand parity, with no maintained sums."""
    if stage==10:
        ids=range(1024)
    elif stage==11:
        ids=range(0,SIZE,8)
    else:
        ids=range(SIZE)
    ids_set=set(ids)
    fan=FAN[stage]
    order=0
    changes=9 if stage==14 else 1
    for n in range(changes):
        after=(parity+n+1)%2
        for i in ids:
            old=16-int(i%8==7)
            order=(order*1000003+128*i+2*old-after)&MASK
    answer=0
    for viewer in range(fan):
        held=parity if viewer==0 and fan>1 else 1-parity
        h=0
        for i in range(SIZE):
            stock=16-int(i%8==7)-held*(i in ids_set)
            h=(31*h+2*stock+int(stock>viewer%16))&MASK
        answer=(answer*1000003+h+viewer)&MASK
    return len(ids)*changes,len(ids)*(1-parity),signed(order),signed(answer)


def audit(rows,arm):
    check(len(rows)==BLOCK*len(FAN) and arm in ("S","I","F"),"standalone shape")
    end=0
    for i,r in enumerate(rows):
        stage=i//BLOCK
        fan=FAN[stage]
        due=i%8==0
        wave=min(128,i//8+1)
        check(r["step"]==i+1 and r["wave"]==wave and r["production"]==wave*100000000 and
              r["subscribers"]==fan and r["checks"]==SIZE*int(due),"clock")
        # Windows records 100 ns steps. Keep sub-resolution samples, and include gaps in span_us.
        check(r["begin"]>=end and r["wall"]>=r["edit_ns"]>=0,"timing")
        end=r["begin"]+r["wall"]
        check(r["checksum"]==int.from_bytes(image(wave)[-4:],"big",signed=True),"published ledger")
        q=SIZE*(int(fan>0)+int(i>=CUT and fan>1)) if arm=="S" else 0
        check(r["queries"]==q and r["reads"]==27*(r["checks"]+q)+3*r["taken"]+2*r["sent"]
              and r["writes"]==r["external"]+r["sent"],"slot operations")
        if i<CUT:
            check(r["external"]==r["held"]==r["order"]==r["edit_ns"]==0,"unexpected edit")
        else:
            check(r["taken"]==r["sent"]==r["inserted"]==r["work"]==r["records"]==0 and
                  r["admitted"]==r["delivered"]==FINAL and
                  r["hash"]==(dry_pulse() if due else 0),"drained")
            check((r["external"],r["held"],r["order"],r["answer"])==external(stage,i%2),
                  f"external write or stale result at {i+1}")


def snapshot(path,j):
    # Convert MC's sparse item stacks into the same two row-major slot arrays as the replay.
    by=chunk(path/(j+".bin"))
    raw=bytearray(SIZE*27*2)
    for i in range(SIZE):
        x,y,z=2+4*(i%4),i//64,(i//4)%16
        for side,kind in enumerate(("minecraft:cobblestone","minecraft:stone")):
            box=by[x+2*side-1,y,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"kind")
            for slot,(item,count) in inventory(box).items():
                check(kind==item and 0<=slot<27 and 1<=count<=64,"stack")
                raw[(side*SIZE+i)*27+slot]=count
    tag=nbt.compound(gzip.decompress((path/(j+".dat")).read_bytes()))[b"data"][1][b"contents"][1][b"foundry"][1]
    kind,body=tag[b"ledger"]
    check(kind==11 and body==image(128),"MC ledger")
    return bytes(raw)+body


def archives(tables):
    witness=expected=None
    for n,driver in ((185,ref.d),(186,direct186_runs)):
        path=driver.EXP/"runs"
        meta=old.manifest(path,[j+ext for j in driver.JOBS for ext in ref.SUFFIX])
        runtime(meta)
        check(meta["sources"]==driver.sources() and meta["jobs"]==driver.JOBS and meta["snapshot"],"MC archive")
        for j in driver.JOBS:
            rows=read(path/(j+".csv.gz"))
            ref.audit(rows,j[-1]=="S")
            state=snapshot(path,j)
            if expected is None: expected,witness=rows,state
            compare(expected,rows,f"{n}/{j}")
            check(state==witness,"MC snapshot")
            tables["verified"].append(verified(n,j,rows))
            for k,scene in enumerate(SCENES[:8]):
                batch=rows[k*BLOCK:(k+1)*BLOCK]
                tables["hosts"].append(dict(round=n,job=j,scene=scene,
                    mean_us=round(mean(r["wall"] for r in batch)/1000,4),
                    view_us=round(mean(r["view_ns"] for r in batch)/1000,4),
                    consumed=BLOCK*SIZE*FAN[k]))
    return expected,witness


def verified(n,j,rows):
    return dict(round=n,job=j,ticks=len(rows),fields=len(FIELDS),slots=2*SIZE*27,
                transfers=rows[-1]["delivered"],production=rows[-1]["production"],
                checks=sum(r["checks"] for r in rows),answers=sum(r["subscribers"] for r in rows),
                final_answer=rows[-1]["answer"])


def timing(j,k,batch,cost):
    name=SCENES[k]
    wall=sorted(r["wall"] for r in batch)
    span=batch[-1]["begin"]+batch[-1]["wall"]-batch[0]["begin"]
    def pct(frac): return wall[math.ceil(BLOCK*frac)-1]/1000
    check(cost["stage"]==k and min(cost["alloc"],cost["cpu"])>=0 and cost["heap"]>0 and
          span>=sum(wall)>0,"cost")
    return dict(job=j,scene=name,n=BLOCK,mean_us=round(mean(wall)/1000,4),p50_us=pct(.5),p95_us=pct(.95),
                p99_us=pct(.99),max_us=max(wall)/1000,zero_ticks=wall.count(0),over50=sum(n>50000000 for n in wall),
                over50_pct=100*sum(n>50000000 for n in wall)/BLOCK,
                cpu_us=round(cost["cpu"]/BLOCK/1000,4),alloc_B=cost["alloc"]/BLOCK,
                heap_end_MiB=round(cost["heap"]/2**20,3),span_us=round(span/BLOCK/1000,4),
                edit_us=round(mean(r["edit_ns"] for r in batch)/1000,4),
                callbacks=BLOCK*FAN[k],visits=BLOCK*FAN[k]*SIZE if j[-1]!="F" else 0,
                **{name:sum(t[name] for t in batch) for name in ("checks","reads","writes","external")})


def trials(root):
    for subdir,driver in (("runs",d),("reverse",mirror)):
        path=root/subdir
        meta=old.manifest(path,[j+ext for j in driver.JOBS for ext in (".csv.gz",".bin.gz","-cost.csv","-gc.txt")])
        check(meta["sources"]==driver.sources() and meta["jobs"]==driver.JOBS and meta["flags"]==d.FLAGS and
              meta["warmups"]==d.LAPS and 'version "21.' in meta["java"],"provenance")
        for j in driver.JOBS:
            yield path,j


def overview(values):
    """Median of six JVM means, with matched directions and observed ranges."""
    for k,scene in enumerate(SCENES):
        arms={a:[values[str(p)+a,k]["span_us"] for p in range(6)] for a in "SIF"}
        row=dict(scene=scene,readers=FAN[k])
        for a,times in arms.items():
            row[a+"_min_us"]=min(times)
            row[a+"_median_us"]=round(median(times),4)
            row[a+"_max_us"]=max(times)
        for a,b in ("SI","IF","SF"):
            row[b+"_faster_than_"+a]=sum(y<x for x,y in zip(arms[a],arms[b]))
        yield row


def report(root,out):
    tables=defaultdict(list)
    expected,state=archives(tables)
    values={}
    for path,j in trials(root):
        rows=read(path/(j+".csv.gz"))
        compare(expected,rows[:CUT],j)
        audit(rows,j[-1])
        check(gzip.decompress((path/(j+".bin.gz")).read_bytes())==state,"final slots or command body")
        tables["verified"].append(verified(187,j,rows[:CUT]))
        with (path/(j+"-cost.csv")).open(encoding="ascii",newline="") as f:
            costs=[{a:int(b) for a,b in r.items()} for r in csv.DictReader(f)]
        check(len(costs)==len(FAN) and len({r["setup"] for r in costs})==1 and
              0<costs[0]["setup"]<=rows[0]["begin"],"stage counters")
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,setup_us=costs[0]["setup"]/1000,
            prefix_ms=sum(t["wall"] for t in rows[:CUT])/1e6,tail_ms=sum(t["wall"] for t in rows[CUT:])/1e6,
            gc_count=len(pauses),gc_ms=round(sum(pauses),4)))
        for k,scene in enumerate(SCENES):
            batch=rows[k*BLOCK:(k+1)*BLOCK]
            x=timing(j,k,batch,costs[k])
            tables["timing"].append(x)
            tables["capacity"].append(capacity(j,scene,batch))
            values[j,k]=x
    for p in range(6):
        for k,scene in enumerate(SCENES):
            for pair in ("SI","IF"):
                a,b=[values[str(p)+arm,k] for arm in pair]
                check(all(a[key]==b[key] for key in ("checks","external","writes","callbacks")),"work")
                tables["pairs"].append(dict(pair=p,scene=scene,contrast=pair,**{
                    key:round(a[key]-b[key],4) for key in ("mean_us","p50_us","p95_us","p99_us",
                                                           "span_us","cpu_us","edit_us","alloc_B")}))
    tables["overview"]=list(overview(values))
    write(tables,out)


if __name__=="__main__":
    cli(report)
