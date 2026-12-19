"""Compare standalone ownership plans to the real 189/192 trace, including transient inventory."""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import math
import re
from statistics import mean,median
import struct

import bound192_runs as bound
import dirty189_report as host
import owner193_runs as drive
import replay187_report as replay
from dirty189_report import check,read,old,write,cli,runtime,capacity,SIZE,SUFFIX,MASK,signed

BLOCK=128
FANS=host.FANS+(3,3,3)
STAGES=host.STAGES+("one_tag","all_tags","retained")
CUT=1024
END=len(FANS)*BLOCK
WORDS=SIZE*27
FIELDS=replay.FIELDS+("edits","intermediate")
ORACLE=FIELDS+("slot_order","checksum")


def compare(expected,rows,job,fields):
    check(len(rows)==len(expected),"length")
    for a,b in zip(expected,rows):
        for name in fields:
            if a[name]!=b[name]:
                raise ValueError(f"{job} tick {a['step']} {name}: {a[name]} != {b[name]}")


def stamp(n,j,rows):
    return dict(round=n,job=j,start=rows[0]["step"],end=rows[-1]["step"],fields=len(FIELDS),
                steps=len(rows),checks=sum(r["checks"] for r in rows),paid=rows[-1]["delivered"],
                visits=SIZE*sum(r["subscribers"] for r in rows),edits=sum(r["edits"] for r in rows),
                slots=2*WORDS)


def witnesses(tables):
    common=None
    stock=b"".join(bytes((16-int(i%8==7),))+bytes(26) for i in range(SIZE))
    final=bytes(WORDS)+stock+replay.image(128)
    for n,driver in ((189,host.d),(192,bound)):
        folder=driver.EXP/"runs"
        meta=old.manifest(folder,[j+k for j in driver.JOBS for k in SUFFIX])
        runtime(meta)
        check(meta["sources"]==driver.sources() and meta["jobs"]==driver.JOBS and meta["snapshot"],"archive")
        for j in driver.JOBS:
            rows=read(folder/(j+".csv.gz"))
            host.audit(rows,j[-1] if n==189 else "I")
            if common is None: common=rows
            compare(common,rows,f"{n}/{j}",FIELDS)
            check(replay.snapshot(folder,j)==final,f"slots or ledger {n}/{j}")
            tables["verified"].append(stamp(n,j,rows))
            for k,name in enumerate(host.STAGES):
                part=rows[k*BLOCK:(k+1)*BLOCK]
                tables["hosts"].append(dict(round=n,job=j,scene=name,
                    **{col.removesuffix("_ns")+"_us":round(mean(x[col] for x in part)/1000,4)
                       for col in ("wall","view_ns","move_ns")}))
    return common


def component(i):
    return 128*(i+1)+1


@lru_cache(None)
def checkpoint(step,layout):
    """The entire wire image is derivable from the fixed schedule and cut."""
    check(step in drive.CUTS and layout in ("A","B"),"cut")
    packed=int(layout=="B")
    wave=min(128,(step+7)//8)
    ledger=replay.image(wave)
    custom=step==1153
    data=bytearray(struct.pack(">4i",0x43480193,step,packed,len(ledger)))
    data.extend(ledger)
    data.extend(bytes(WORDS))
    for i in range(SIZE):
        data.extend(struct.pack(">i",0 if custom else component(i)))
    for i in range(SIZE):
        count=(wave+6-i%8)//8
        if packed:
            data.extend(struct.pack(">i",-1 if custom else count))
            if not custom: continue
        slots=[0]*27
        slots[0]=component(i) if custom else count
        if custom: slots[17]=count
        data.extend(struct.pack(">27i",*slots))
    return bytes(data)+struct.pack(">I",replay.crc32c(data))


@lru_cache(None)
def tail(stage,even):
    """Hold the same ordinary totals while switching component identity and slot number."""
    order=0
    if stage in (8,9):
        for i in range(1 if stage==8 else SIZE):
            n=16-int(i%8==7)
            first,other,hand=(component(i),n,0) if even else (n,0,component(i))
            order=(order*1000003+((first*67+other)*1000003+hand))&MASK
    answer=mid=0
    for reader in range(3):
        digest=0
        for i in range(SIZE):
            q=16-int(i%8==7)
            if stage==10 and reader==1 and i<2:
                q+=2*i-1
            digest=(digest*31+2*q+(q>reader))&MASK
        if reader==1: mid=signed(digest)
        answer=(answer*1000003+digest+reader)&MASK
    return signed(answer),mid,signed(order)


def audit(rows,arm,start):
    check(len(rows)==END-start,"shape")
    compact=arm=="B"
    end=0
    for i,r in enumerate(rows,start):
        k=i//BLOCK
        check(r["step"]==i+1 and r["begin"]>=end and
              r["wall"]>=r["view_ns"]+r["move_ns"] and min(r["move_ns"],r["view_ns"])>=0,"time")
        end=r["begin"]+r["wall"]
        wave=min(128,i//8+1)
        check(r["wave"]==wave and r["checksum"]==int.from_bytes(replay.image(wave)[-4:],"big",signed=True),
              "command publication")
        if i>=CUT:
            check((r["answer"],r["intermediate"],r["slot_order"])==tail(k,i%2==0),"alias or tagged slot")
            check(r["subscribers"]==3 and r["checks"]==SIZE*(i%8==0) and
                  r["hash"]==(replay.dry_pulse() if i%8==0 else 0) and
                  r["production"]==12800000000 and r["work"]==r["records"]==0 and
                  r["admitted"]==r["delivered"]==130048 and r["inserted"]==r["sent"]==r["taken"]==0
                  and r["edits"]==(2,2*SIZE,4)[k-8],"tail")
        else:
            check(r["slot_order"]==0,"unexpected tag")
        if k<8:
            refresh=SIZE if i==start else r["sent"]
            queries=0 if compact else refresh+(2*SIZE if k==7 else host.MOVES[k]*4)
        elif k==8:
            queries=1+SIZE*(i==start and not compact)
        elif k==9:
            queries=SIZE*(1+(i==start))
        else:
            queries=SIZE*(2+(i>10*BLOCK))
        materialized=0
        if compact:
            if k==7: materialized=2*WORDS
            if i==8*BLOCK: materialized=27
            if i==9*BLOCK: materialized=27*(SIZE-1)
        expanded=SIZE if not compact or k>=9 else int(k==8)
        storage=5*SIZE+4*SIZE*compact+4*WORDS*(not compact or k>=7)
        check((r["queries"],r["probes"])==(queries,2*(r["sent"]+r["edits"])),"read volume")
        check((r["expanded"],r["materialized"],r["validated"],r["storage_B"],r["alias"])==
              (expanded,materialized,2*WORDS*int(compact and k==7),storage,int(k==10)),
              "materialization")


def timing(j,k,batch,cost):
    n=len(batch)
    wall=sorted(r["wall"] for r in batch)
    def pct(p): return wall[math.ceil(n*p)-1]/1000
    def avg(key): return round(mean(r[key] for r in batch)/1000,4)
    def amount(key): return sum(r[key] for r in batch)
    span=batch[-1]["begin"]+batch[-1]["wall"]-batch[0]["begin"]
    check(cost["stage"]==k and span>=sum(wall)>0 and min(cost["alloc"],cost["cpu"])>=0 and
          cost["heap"]>0 and cost["setup"]>0,"stage counters")
    return dict(job=j,scene=STAGES[k],n=n,mean_us=avg("wall"),p50_us=pct(.5),p95_us=pct(.95),p99_us=pct(.99),
                max_us=max(wall)/1000,over50=sum(x>50000000 for x in wall),
                over50_pct=100*sum(x>50000000 for x in wall)/n,move_us=avg("move_ns"),view_us=avg("view_ns"),
                cpu_us=round(cost["cpu"]/1000/n,4),alloc_B=round(cost["alloc"]/n,4),
                span_us=round(span/1000/n,4),gap_ms=(span-sum(wall))/1e6,heap_end_MiB=round(cost["heap"]/2**20,4),
                freeze_us=cost["freeze"]/1000,storage_B=batch[-1]["storage_B"],expanded=batch[-1]["expanded"],
                observed=sum(r["subscribers"]*SIZE for r in batch),edits=amount("edits"),sent=amount("sent"),
                publish_B=sum(len(replay.image(r["wave"])) for r in batch if r["checks"] and r["step"]<=CUT),
                scan_B=4*27*amount("queries"),probe_B=4*amount("probes"),
                materialized_B=4*amount("materialized"),validated_B=4*amount("validated"))


def report(root,out):
    path=root/"runs"
    jobs=drive.JOBS+list(drive.RESUME)
    def start(j): return drive.RESUME[j][1] if j in drive.RESUME else 0
    files=[j+ext for j in jobs for ext in (".csv.gz","-cost.csv","-gc.txt")]
    files.extend(f"{j}-{k}.bin.gz" for j in jobs for k in drive.CUTS if k>start(j))
    meta=old.manifest(path,files)
    check(meta["sources"]==drive.sources() and meta["jobs"]==drive.JOBS and meta["restarts"]==list(drive.RESUME)
          and meta["flags"]==drive.FLAGS and meta["warmups"]==3 and 'version "21.' in meta["java"],"provenance")
    tables=defaultdict(list)
    common=witnesses(tables)
    all_rows=None
    costs={}
    for j in jobs:
        rows=read(path/(j+".csv.gz"))
        cut=start(j)
        if not cut:
            compare(common,rows[:CUT],j,FIELDS)
            tables["verified"].append(stamp(193,j,rows[:CUT]))
            if all_rows is None: all_rows=rows
        compare(all_rows[cut:],rows,j,ORACLE)
        audit(rows,j[-1],cut)
        with (path/(j+"-cost.csv")).open(encoding="ascii",newline="") as f:
            charges=[{a:int(b) for a,b in z.items()} for z in csv.DictReader(f)]
        check(len(charges)==len(STAGES)-cut//BLOCK and len({q["setup"] for q in charges})==1,"counters")
        for t in drive.CUTS:
            if t<=cut: continue
            file=path/f"{j}-{t}.bin.gz"
            raw=gzip.decompress(file.read_bytes())
            check(raw==checkpoint(t,j[-1]),f"snapshot {j} {t}")
            tables["cuts"].append(dict(job=j,step=t,raw_B=len(raw),gzip_B=file.stat().st_size,
                pending=1024 if t==512 else 0,tagged=SIZE if t==1153 else 0,
                freeze_us=charges[(t-1)//BLOCK-cut//BLOCK]["freeze"]/1000))
        pauses=[float(x) for x in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,source=drive.RESUME[j][0] if cut else "empty",cut=cut,
            setup_us=charges[0]["setup"]/1000,verified_steps=len(rows),new_deliveries=sum(r["sent"] for r in rows),
            gc_count=len(pauses),gc_ms=round(sum(pauses),4)))
        for charge in charges:
            k=charge["stage"]
            part=rows[max(0,k*BLOCK-cut):(k+1)*BLOCK-cut]
            x=timing(j,k,part,charge)
            if cut:
                tables["cold"].append(x)
            else:
                tables["timing"].append(x)
                tables["capacity"].append(capacity(j,STAGES[k],part))
                costs[j,k]=x
    for k,name in enumerate(STAGES):
        differences=[]
        for p in range(6):
            a,b=[costs[str(p)+arm,k] for arm in "AB"]
            check(all(a[col]==b[col] for col in ("n","observed","edits","sent","publish_B")),"same work")
            deltas={col:round(a[col]-b[col],4) for col in
                    ("mean_us","p50_us","p95_us","p99_us","span_us","move_us","view_us","alloc_B","cpu_us")}
            tables["pairs"].append(dict(pair=p,scene=name,**deltas))
            differences.append(deltas["mean_us"])
        summary=dict(scene=name,B_faster=sum(v>0 for v in differences),delta_us=round(median(differences),4))
        for arm in "AB":
            samples=[costs[str(p)+arm,k] for p in range(6)]
            means=[r["mean_us"] for r in samples]
            summary[arm+"_min_us"]=min(means)
            summary[arm+"_median_us"]=round(median(means),4)
            summary[arm+"_max_us"]=max(means)
            summary[arm+"_p99_us"]=round(median(r["p99_us"] for r in samples),4)
        tables["overview"].append(summary)
    write(tables,out)


if __name__=="__main__":
    cli(report)
