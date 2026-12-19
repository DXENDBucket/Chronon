"""Check every variable transfer, both ordered aggregates, all delivered values and 211 equivalence."""
import csv
import gzip
import re
from collections import defaultdict
from functools import lru_cache
from statistics import median
from unittest.mock import patch

import net217_runs as d
import range208_report as prior
import window211_report as server
from range208_report import base,check,read,compare,write,cli,MASK,SIZE,signed,capacity

MODES="WDLBT"
CONTRASTS=("WB","WL","LB","WD","DB","BT")
# (name, pairs, operations per pair, readers). Each stage is restored independently.
BRANCH=(
    ("1x1",1,1,SIZE),("1x2",1,2,SIZE),("1x8",1,8,SIZE),
    ("512x1",512,1,SIZE),("256x2",256,2,SIZE),("64x8",64,8,SIZE),
    ("4096x1",4096,1,SIZE),("2048x2",2048,2,SIZE),("512x8",512,8,SIZE),
    ("cancel",512,8,SIZE),("65536",1,2,65536),("1048576",1,2,1048576))
NAMES=(*base.STAGES,*(x[0] for x in BRANCH))
FIELDS=(*prior.FIELDS,"callbacks")


def reference(jars):
    run=server.d
    path=run.EXP/"runs"
    meta=prior.old.manifest(path,[j+k for j in run.JOBS for k in prior.SUFFIX])
    prior.runtime(meta)
    check(meta["sources"]==run.sources() and meta["jobs"]==run.JOBS and meta["snapshot"],"211 inputs")
    check(jars=={k.removeprefix("fuse/"):v for k,v in meta["server"].items()
                 if k.startswith("fuse/")},"211 SPI jars")
    first=None
    with patch.multiple(server.ref,FANS=run.j.old.FANS,MOVES=run.j.old.MOVES,expected=server.f.expected):
        for j in run.JOBS:
            rows=read(path/(j+".csv.gz"))
            server.audit(rows,j)
            server.ref.disk(path,j)
            if first is None: first=rows
            else: compare(first,rows,j,FIELDS)
    return first


@lru_cache(None)
def ordinary(pulse,fan):
    # No block formulas. Fold each position in a hypothetical no-move vector.
    prefix=list(base.prefix(pulse,fan))
    prefix[1]=prefix[17]
    answer=proof=0
    for v in range(fan):
        value=prefix[v%16]
        answer=(answer*1000003+value+v)&MASK
        proof=(((proof<<7)|(proof>>57))^value)&MASK
    return tuple(prefix),answer,proof


@lru_cache(None)
def expectation(stage,step):
    """Independent inventory. Check each operation; only reader 1 sees the moved inventory."""
    name,pairs,repeat,fan=BRANCH[stage-8]
    pulse=(step-1)//8
    stock=[(pulse+7-i%8)//8 for i in range(SIZE)]
    original=stock.copy()
    pages=set()
    route=0
    for phase in (0,1):
        index=(101*step+17)%4096
        for _ in range(pairs):
            a=index*2
            pages.add(a//64)
            for j in range(repeat):
                side=(phase+(j if name=="cancel" else 0))%2
                src,dst=a+side,a+1-side
                check(0<stock[src]<=64 and 0<=stock[dst]<64,"invalid move")
                stock[src]-=1
                stock[dst]+=1
                route=(route*1000003+65536*src+dst)&MASK
            index=(index+38*step+43)%4096
        if phase==0:
            middle=0
            for x in stock: middle=(31*middle+2*x+(x>=2))&MASK
    check(stock==original,"unrestored branch")
    # Replace the one exceptional value at its actual position in both scalar aggregates.
    plain,answer,proof=ordinary(pulse,fan)
    old=plain[1]&MASK
    answer=(answer+(middle-old)*pow(1000003,fan-2,1<<64))&MASK
    turn=7*(fan-2)%64
    delta=old^middle
    proof^=((delta<<turn)|(delta>>(64-turn)))&MASK
    prefix=(plain[0],signed(middle),*plain[2:])
    return signed(route),2*len(pages),prefix,signed(answer),signed(proof)


def audit(rows,mode,stage):
    if stage<8:
        prior.audit(rows,"D" if mode=="D" else "W",stage)
        return
    name,pairs,repeat,fan=BRANCH[stage-8]
    fallback=2*int(mode=="W" and repeat>1 and name!="cancel")
    tracked=int(mode!="D")
    check(len(rows)==128,"branch coverage")
    end=0
    for step,r in enumerate(rows,513):
        label=f"{mode} {name} tick {step}"
        check(r["step"]==step and r["begin"]>=end and r["wall"]>=
              r["move_ns"]+r["view_ns"]+r["verify_ns"] and
              min(r["move_ns"],r["view_ns"],r["verify_ns"])>=0,label+" time")
        end=r["begin"]+r["wall"]
        route,pages,prefix,answer,proof=expectation(stage,step)
        check((r["callbacks"],r["subscribers"],r["route"],r["edits"])==
              (fan,fan,route,4*pairs*repeat),label+" route")
        touched=tracked*4*pairs
        refresh=fallback+int(step==513)
        check((r["touched"],r["reads"],r["pages"],r["revokes"])==
              (touched,touched,pages*tracked,fallback),label+" invalidation")
        check((r["refreshes"],r["visits"],r["folds"])==(refresh,refresh*SIZE,0),label+" rebuild")
        check(tuple(r[k] for k in base.PREFIX)==prefix and r["intermediate"]==prefix[1],label+" intermediate")
        check((r["answer"],r["proof"])==(answer,proof),label+" result")
        check(not any(r[k] for k in ("materialized","validated","expanded","queries","alias")) and
              r["storage_B"]==9*SIZE and r["probes"]==2*(r["sent"]+r["edits"]),label+" stock")
        check(r["checksum"]==base.image((step-1)//8),label+" ledger")


def provenance(path):
    files=[j+s for j in d.JOBS for s in (".csv.gz","-gc.txt","-plan.txt","-cost.csv",
                                         "-512.bin.gz","-640.bin.gz","-1024.bin.gz")]
    meta=prior.old.manifest(path,files+["contract.txt"])
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["flags"]==d.FLAGS and
          meta["warmups"]==2 and 'version "21.' in meta["java"] and
          set(meta["jars"])=={n+".jar" for n in d.base.spi.MODS} and len(set(meta["jars"].values()))==4 and
          set(meta["generated"])=={"Plan.java","Invalidation.java","Scope.java"},"provenance")
    safety="ranges=256 thresholds=16 modes=WDLB staleAmount=D staleAddress=WDLB periods=11 copy="
    check((path/"contract.txt").read_text().splitlines()==[safety+x for x in ("false","true")],"safety")
    base.plan(path,"0D")
    return meta["jars"]


def report(root,out):
    path=root/"runs"
    ref=reference(provenance(path))
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        check((path/(j+"-plan.txt")).read_bytes()==(path/"0D-plan.txt").read_bytes(),"declarations")
        rows=read(path/(j+".csv.gz"))
        check(len(rows)==len(NAMES)*128,"shape")
        compare(ref,rows[:1024],j,FIELDS)
        for cut in (512,640,1024):
            check(gzip.decompress((path/f"{j}-{cut}.bin.gz").read_bytes())==prior.checkpoint(cut),"cut")
        with (path/(j+"-cost.csv")).open(encoding="ascii",newline="") as f:
            charges=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
        check(len(charges)==len(NAMES),"coverage")
        order=sorted(range(len(NAMES)),key=lambda k:charges[k]["sequence"])
        transform=(lambda k:k,lambda k:11-k,lambda k:(5*k+5)%12,lambda k:(7*k+6)%12)
        permutation=transform[min(3,int(j[0]))]
        check(order==list(range(8))+[8+permutation(k) for k in range(12)],"sequence")
        end=0
        for idx,k in enumerate(order):
            last=rows[(k+1)*128-1]
            check(charges[k]["sequence"]==idx and charges[k]["stage"]==k and rows[k*128]["begin"]>=end,
                  "cadence")
            end=last["begin"]+last["wall"]
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["verified"].append(dict(job=j,reference=211,processes=len(server.d.JOBS),fields=len(FIELDS),
             ticks=1024,callbacks=sum(r["callbacks"] for r in rows[:1024]),edits=sum(r["edits"] for r in rows[:1024]),
             paid=rows[1023]["delivered"],branches=len(BRANCH),branch_callbacks=sum(r["callbacks"] for r in rows[1024:]),
             pauses=len(pauses),pause_ms=round(sum(pauses),4)))
        for k,scene in enumerate(NAMES):
            part=rows[k*128:(k+1)*128]
            if k>=8: compare(ref[512:640],part,j,prior.LEDGER)
            audit(part,j[-1],k)
            c=charges[k]
            x=prior.timing(j,scene,part,c)
            x.update(sequence=c["sequence"],setup_us=c["setup"]/1000,
                     **{key:sum(t[key] for t in part) for key in
                        ("pages","touched","reads","revokes","materialized","validated","probes")})
            tables["timing"].append(x)
            windows=capacity(j,scene,part)
            spans=[(part[i+31]["begin"]+part[i+31]["wall"]-part[i]["begin"])/1e6 for i in range(0,128,32)]
            windows.update({f"span{i}_ms":v for i,v in enumerate(spans)})
            debt=peak=0
            for i,t in enumerate(part):
                elapsed=(part[i+1]["begin"]-t["begin"]) if i<127 else t["wall"]
                debt=max(0,debt+elapsed-50_000_000)
                peak=max(peak,debt)
            windows.update(peak_debt_ms=peak/1e6,end_debt_ms=debt/1e6)
            tables["capacity"].append(windows)
            costs[j,k]=x
    for k,scene in enumerate(NAMES):
        pairs,repeat,fan=(int(k!=0),1,base.FANS[k]) if k<8 else BRANCH[k-8][1:]
        row=dict(scene=scene,pairs=pairs,repeat=repeat,readers=fan)
        for mode in MODES:
            times=[costs[str(i)+mode,k]["mean_us"] for i in range(5)]
            row.update({mode+"_min_us":min(times),mode+"_median_us":median(times),mode+"_max_us":max(times)})
        for contrast in CONTRASTS:
            win=0
            for p in range(5):
                a,b=[costs[str(p)+m,k] for m in contrast]
                check(all(a[q]==b[q] for q in ("checks","taken","sent","edits","callbacks","probes")),"payload")
                win+=a["mean_us"]>b["mean_us"]
                tables["pairs"].append(dict(pair=p,scene=scene,contrast=contrast,
                    **{q:round(a[q]-b[q],4) for q in ("mean_us","p50_us","p95_us","p99_us","move_us",
                                                       "view_us","verify_us","alloc_B","cpu_us")}))
            row[contrast[1]+"_faster_than_"+contrast[0]]=win
        tables["overview"].append(row)
    write(tables,out)


if __name__=="__main__":
    cli(report)
