"""Audit complete 204 replays, rebuild branch outcomes and verify page/word/delta charges offline."""
import csv
import gzip
import math
import re
from collections import defaultdict
from functools import lru_cache
from statistics import mean,median
from unittest.mock import patch

import fuse201_report as base
import joint204_report as real
import range208_runs as d
from fuse201_report import old,owner,check,read,compare,runtime,capacity,write,cli,MASK,SIZE,signed,SUFFIX

BRANCH=(("single",1,1),("local64",64,1),("spread64",64,64),("local128",128,1),
        ("spread128",128,32),("local512",512,1),("spread512",512,8),("local2048",2048,1),
        ("dense",4096,1),("raw",1,1))
NAMES=(*base.STAGES,*(x[0] for x in BRANCH))
ARMS="FPWD"
FIELDS=base.FIELDS+("proof",)
LEDGER=tuple(k for k in FIELDS if k not in ("proof","answer","subscribers","edits","intermediate"))


def witness():
    path=real.d.EXP/"runs"
    meta=old.manifest(path,[j+k for j in real.d.JOBS for k in SUFFIX])
    runtime(meta)
    check(meta["sources"]==real.d.sources() and meta["jobs"]==real.d.JOBS and meta["snapshot"],"204 inputs")
    first=None
    with patch.multiple(real.ref,FANS=base.FANS,MOVES=real.d.old.MOVES,expected=real.f.expected):
        for job in real.d.JOBS:
            rows=read(path/(job+".csv.gz"))
            real.audit(rows,job)
            real.ref.disk(path,job)
            if first is None: first=rows
            else: compare(first,rows,job,FIELDS)
    return first


@lru_cache(None)
def layout(stage):
    n,stride=(int(stage>0),1) if stage<8 else BRANCH[stage-8][1:]
    addresses=tuple((2*k*stride,2*k*stride+1) for k in range(n))
    h=0
    for flip in (0,1):
        for pair in addresses:
            h=(1000003*h+(pair[flip]<<16)+pair[1-flip])&MASK
    pages=len({a//64 for pair in addresses for a in pair})
    return addresses,signed(h),pages


@lru_cache(None)
def branch(stage,pulse):
    """Compute the full moved fold at reader 1. Reassemble every returned value in order."""
    values=list(base.prefix(pulse,SIZE))
    stock=[(pulse+7-i%8)//8 for i in range(SIZE)]
    for a,b in layout(stage)[0]:
        stock[a]-=1
        stock[b]+=1
    check(min(stock)>0 and sum(stock)==pulse*1024,"stock")
    h=0
    for n in stock: h=(31*h+2*n+int(n>=2))&MASK
    values[1]=signed(h)
    answer=proof=0
    for v in range(SIZE):
        value=values[v if v<18 else 2+(v-2)%16]
        answer=(answer*1000003+value+v)&MASK
        proof=(((proof<<7)|(proof>>57))^value)&MASK
    return tuple(values),signed(answer),signed(proof)


def audit(part,mode,stage):
    first=stage*128 if stage<8 else 512
    pairs,route,pages=layout(stage)
    n=len(pairs)
    raw=stage in (7,len(NAMES)-1)
    tracked=mode in ("P","W") and not raw
    fan=base.FANS[stage] if stage<8 else SIZE
    revokes=2*int(mode=="F" and not raw and n>0)
    end=0
    check(len(part)==128,"length")
    for i,r in enumerate(part,first):
        pulse=i//8
        check(r["step"]==i+1 and r["begin"]>=end and
              r["wall"]>=r["move_ns"]+r["view_ns"]+r["verify_ns"] and
              min(r["move_ns"],r["view_ns"],r["verify_ns"])>=0,"time")
        end=r["begin"]+r["wall"]
        check((r["callbacks"],r["subscribers"],r["edits"],r["route"])==(fan,fan,n*4,route),"route")
        refresh=int(i==0 or (stage>=8 and i==512))+2*raw+revokes
        check((r["folds"],r["refreshes"],r["visits"],r["revokes"])==
              (0,refresh,refresh*SIZE,revokes),"full rebuild")
        check((r["pages"],r["touched"],r["reads"])==
              (2*pages*tracked,4*n*tracked,(2*pages*64 if mode=="P" else 4*n)*tracked),"scope")
        check((r["materialized"],r["validated"],r["expanded"],r["queries"],r["alias"])==
              (2*owner.WORDS*raw,2*owner.WORDS*raw,0,0,0),"raw")
        check(r["probes"]==2*(r["sent"]+r["edits"]) and r["storage_B"]==9*SIZE+4*owner.WORDS*raw,"owner")
        check(r["checksum"]==base.image(pulse),"ledger")
        if stage<8:
            prefix=base.prefix(pulse,fan)
        else:
            prefix,answer,proof=branch(stage,pulse)
            check((r["answer"],r["proof"])==(answer,proof),"terminal vector")
        check(tuple(r[f] for f in base.PREFIX)==prefix and r["intermediate"]==prefix[1],"intermediate")


@lru_cache(None)
def checkpoint(cut):
    # Same byte format and fixed input schedule as 193. Also verify our 640 branch image.
    with patch.object(owner.drive,"CUTS",(*owner.drive.CUTS,640)):
        return owner.checkpoint(cut,"B")


def timing(job,scene,part,cost):
    walls=sorted(t["wall"] for t in part)
    def pct(p): return walls[math.ceil(len(walls)*p)-1]/1000
    def avg(key): return round(mean(t[key] for t in part)/1000,4)
    gaps=[b["begin"]-a["begin"]-a["wall"] for a,b in zip(part,part[1:])]
    n=len(part)
    over=sum(t>50000000 for t in walls)
    check(n==128 and min(gaps)>=0 and min(walls)>0 and min(cost.values())>=0 and cost["heap"]>0,"cost")
    return dict(job=job,scene=scene,n=n,mean_us=avg("wall"),p50_us=pct(.5),p95_us=pct(.95),
                p99_us=pct(.99),max_us=max(walls)/1000,span_us=round((sum(walls)+sum(gaps))/n/1000,4),
                max_gap_us=max(gaps)/1000,over50=over,over50_pct=100*over/n,move_us=avg("move_ns"),
                view_us=avg("view_ns"),verify_us=avg("verify_ns"),cpu_us=round(cost["cpu"]/n/1000,4),
                alloc_B=round(cost["alloc"]/n,3),heap_end_MiB=round(cost["heap"]/2**20,4),
                freeze_us=cost["freeze"]/1000,**{key:sum(t[key] for t in part) for key in
                    ("checks","sent","taken","edits","callbacks","folds","refreshes","visits")})


def report(root,out):
    path=root/"runs"
    files=[j+s for j in d.JOBS for s in (".csv.gz","-gc.txt","-plan.txt","-cost.csv",
                                         "-512.bin.gz","-640.bin.gz","-1024.bin.gz")]
    meta=old.manifest(path,files+["contract.txt"])
    check(meta["sources"]==d.inputs() and meta["jobs"]==d.JOBS and meta["flags"]==d.FLAGS and
          meta["warmups"]==2 and 'version "21.' in meta["java"] and
          set(meta["jars"])=={n+".jar" for n in d.base.spi.MODS} and len(set(meta["jars"].values()))==4,
          "provenance")
    check((path/"contract.txt").read_text().splitlines()==
          ["modes=4 repeated=512 swallowedFailures=4 hiddenHostWritesStale=PWD"],"safety")
    reference=witness()
    tables=defaultdict(list)
    costs={}
    base.plan(path,"0D")
    for j in d.JOBS:
        check((path/(j+"-plan.txt")).read_bytes()==(path/"0D-plan.txt").read_bytes(),"declarations")
        rows=read(path/(j+".csv.gz"))
        check(len(rows)==len(NAMES)*128,"shape")
        compare(reference,rows[:1024],j,FIELDS)
        for cut in (512,640,1024):
            check(gzip.decompress((path/f"{j}-{cut}.bin.gz").read_bytes())==checkpoint(cut),"cut")
        with (path/(j+"-cost.csv")).open(encoding="ascii",newline="") as f:
            charges=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        check(len(charges)==len(NAMES),"coverage")
        order=sorted(range(len(NAMES)),key=lambda k:charges[k]["sequence"])
        end=0
        for idx,k in enumerate(order):
            last=rows[(k+1)*128-1]
            check(charges[k]["sequence"]==idx and charges[k]["stage"]==k and rows[k*128]["begin"]>=end,
                  "cadence")
            end=last["begin"]+last["wall"]
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["verified"].append(dict(job=j,reference="204",processes=len(real.d.JOBS),fields=len(FIELDS),
             ticks=1024,callbacks=sum(r["callbacks"] for r in rows[:1024]),edits=sum(r["edits"] for r in rows[:1024]),
             paid=rows[1023]["delivered"],branches=len(BRANCH),branch_callbacks=sum(r["callbacks"] for r in rows[1024:]),
             pauses=len(pauses),pause_ms=round(sum(pauses),4)))
        for k,scene in enumerate(NAMES):
            part=rows[k*128:(k+1)*128]
            if k>=8: compare(reference[512:640],part,j,LEDGER)
            audit(part,j[-1],k)
            c=charges[k]
            x=timing(j,scene,part,c)
            x.update(sequence=c["sequence"],setup_us=c["setup"]/1000,
                     **{key:sum(t[key] for t in part) for key in
                        ("pages","touched","reads","revokes","materialized","validated","probes")})
            tables["timing"].append(x)
            tables["capacity"].append(capacity(j,scene,part))
            costs[j,k]=x
    for k,scene in enumerate(NAMES):
        pairs,_,pages=layout(k)
        row=dict(scene=scene,pairs=len(pairs),pages_per_call=pages,readers=base.FANS[k] if k<8 else SIZE)
        for mode in ARMS:
            times=[costs[str(i)+mode,k]["mean_us"] for i in range(3)]
            row.update({mode+"_min_us":min(times),mode+"_median_us":median(times),mode+"_max_us":max(times)})
        for contrast in ("FP","FW","FD","PW","PD","WD"):
            win=0
            for p in range(3):
                a,b=[costs[str(p)+m,k] for m in contrast]
                check(all(a[q]==b[q] for q in ("checks","taken","sent","edits","callbacks","probes")),"payload")
                win+=a["mean_us"]>b["mean_us"]
                tables["pairs"].append(dict(pair=p,scene=scene,contrast=contrast,
                    **{q:round(a[q]-b[q],4) for q in ("mean_us","p50_us","p95_us","p99_us","move_us",
                                                       "view_us","alloc_B","cpu_us")}))
            row[contrast[1]+"_faster_than_"+contrast[0]]=win
        tables["overview"].append(row)
    write(tables,out)


if __name__=="__main__":
    cli(report)
