"""Compare one and two synchronous file calls in experiment 32."""
import argparse
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import fmean,median

import sync_cuts as cuts
import sync_runs as run

MS=1_000_000
PERIOD=50*MS
STAGES=("create","open","before","first","between","second","after","close")
COSTS=(*STAGES,"writes_ns","outside","wall","cpu","alloc","readback","delete")
METRICS=("wall","writes_ns","first","second","outside","before","between","cpu","alloc")
GUARD="FRAME_OK shape, bytes, failures, overflow. Second-call fault split failed after 2 calls and 10 bytes, joined succeeded"


def require(ok,detail):
    if not ok:
        raise ValueError(detail)


def balance(order):
    require(len(order)==256,"phase size")
    for start in range(0,len(order),16):
        rows=[order[i:i+4] for i in range(start,start+16,4)]
        require(all(sorted(s)==list("0123") for s in [*rows,*zip(*rows)]),"quartet or position")
        edges=Counter((a,b) for row in rows for a,b in zip(row,row[1:]))
        require(edges=={(a,b):1 for a in "0123" for b in "0123" if a!=b},"transition balance")


def provenance(root,extra):
    source=cuts if extra else run
    meta=json.loads((root/"manifest.json").read_text())
    require(meta["sources"]==source.sources() and meta["input"]==run.fixture(),"sources or input")
    require(meta["flags"]==run.FLAGS and 'version "21.' in meta["java"].splitlines()[0] and
            meta["javac"].startswith("javac 21."),"runtime")
    require(meta["seed"]==run.SEED and len(meta["runs"])==run.FORKS==8,"setup")
    expected={"Sync32","Sync32$Input","Sync32$Meter","Sync32$Sample","Sync32$Frame"}
    if extra:
        require(tuple(meta["cuts"])==cuts.CUTS and
                meta["generated"]==hashlib.sha256(cuts.generate().encode()).hexdigest(),"cut template")
    else:
        require(meta["guards"]==GUARD,"failure guards")
        expected.update(("FrameCheck","FrameCheck$Sink"))
    require(set(meta["classes"])=={s+".class" for s in expected},"compiled class set")
    names=[f"{i}.csv" for i in range(8)]
    require(meta["files"]=={s:run.lab.digest(root/s) for s in names},"raw files")
    for i,r in enumerate(meta["runs"]):
        require(r["fork"]==i and r["orders"]==[source.plan(i,p) for p in range(2)],"schedule")
        fields=r["check"].split()
        require(len(fields)==6 and fields[:4]==["SYNC32_OK","640",str(meta["input"]["packed"]),
                str(meta["input"]["raw"])] and int(fields[5])>0,"incomplete JVM")
        for order in r["orders"]:
            balance(order)
    require(len({r["check"] for r in meta["runs"]})==1,"file system or heap changed")
    return meta


def unpack(r,packed,extra=False):
    mode=r["mode"]
    require(mode in range(4) and min(v for k,v in r.items() if k!="index")>=0,"bad row")
    cut=cuts.CUTS[mode] if extra else (10 if mode%2==0 else packed)
    split=cut<packed
    require((r["writes"],r["first_bytes"],r["second_bytes"])==
            (1+int(split),cut,packed-cut),"write shape")
    require((r["closes"],r["flushes"])==((2,3) if mode==2 and not extra else (1,0)),"lifecycle")
    a,b=r["first_start"],r["first_end"]
    c,d=r["second_start"],r["second_end"]
    if not split:
        require(c==d==0,"spurious second write")
        c=d=b
    require(r["due"]<=r["begin"]<=r["created"]<=r["opened"]<=a<=b<=c<=d<=
            r["closing"]<=r["end"]<=r["checked"]<=r["cleaned"],"clock order")
    times=dict(create=r["created"]-r["begin"],open=r["opened"]-r["created"],before=a-r["opened"],
               first=b-a,between=c-b,second=d-c,after=r["closing"]-d,close=r["end"]-r["closing"])
    wall=r["end"]-r["begin"]
    writes=times["first"]+times["second"]
    require(sum(times.values())==wall and 0<wall and r["close_ns"]<=times["close"],"stage budget")
    return dict(**{k:r[k] for k in ("fork","phase","cadence","index","mode","first_bytes","second_bytes",
                                     "cpu","alloc","heap","gc_count","gc_ms")},
                **times,wall=wall,writes_ns=writes,outside=wall-writes,
                readback=r["checked"]-r["end"],delete=r["cleaned"]-r["checked"],
                lag=r["begin"]-r["due"] if r["due"] else None,
                late=int(r["end"]>r["due"]+PERIOD) if r["due"] else None)


def load(root,extra=False):
    meta=provenance(root,extra)
    records=[]
    phases=[]
    for f,proc in enumerate(meta["runs"]):
        with (root/f"{f}.csv").open(newline="") as src:
            rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(src)]
        require(len(rows)==640,"warmup and measurement count")
        last=0
        for p,order in enumerate(proc["orders"]):
            block=rows[p*320:(p+1)*320]
            cadence=(f+p)%2
            start=block[64]["due"]
            require(bool(start)==bool(cadence),"cadence anchor")
            for i,r in enumerate(block,-64):
                require((r["fork"],r["phase"],r["cadence"],r["warmup"],r["index"],r["mode"])==
                        (f,p,cadence,int(i<0),i,int(order[i])),"trial identity")
                require(last<=r["begin"] and r["due"]==(start+i*PERIOD if cadence and i>=0 else 0),"cadence")
                last=r["cleaned"]
                item=unpack(r,meta["input"]["packed"],extra)
                if i>=0:
                    records.append(item)
            ts=records[-256:]
            measured=block[64:]
            if cadence:
                for t,r in zip(ts,measured,strict=True):
                    # Planned releases are never skipped. Count earlier closes
                    # that are still outstanding at the nominal release time.
                    t["prior"]=sum(x["end"]>r["due"] for x in measured[:r["index"]])
                    t["unfinished"]=sum(x["end"]>r["due"]+PERIOD for x in measured[:r["index"]+1])
            else:
                for t in ts:
                    t.update(prior=None,unfinished=None)
            phases.append(dict(fork=f,phase=p,cadence=cadence,samples=len(ts),
                elapsed=block[-1]["end"]-block[64]["begin"],span=block[-1]["cleaned"]-block[64]["begin"],
                mean_gap=round((block[-1]["begin"]-block[64]["begin"])/255,3),
                max_lag=max(t["lag"] for t in ts) if cadence else None,
                max_prior=max(t["prior"] for t in ts) if cadence else None,
                last_unfinished=ts[-1]["unfinished"],completed=len(ts),
                late=sum(t["late"] for t in ts) if cadence else None,
                over50=sum(t["wall"]>PERIOD for t in ts),gc_ms=sum(t["gc_ms"] for t in ts)))
    return records,phases


def groups(rows,fields):
    result={}
    for r in rows:
        result.setdefault(tuple(r[k] for k in fields),[]).append(r)
    return sorted(result.items())


def describe(rows):
    for cadence in range(2):
        for mode in range(4):
            g=[t for t in rows if (t["cadence"],t["mode"])==(cadence,mode)]
            for fork in [-1,*range(8)]:
                items=g if fork<0 else [r for r in g if r["fork"]==fork]
                n=len(items)
                require(n==(512 if fork<0 else 64),"arm count")
                stats=dict(cadence=cadence,mode=mode,fork=fork,samples=n,first_bytes=g[0]["first_bytes"],
                           second_bytes=g[0]["second_bytes"])
                stats.update({k:round(fmean(r[k] for r in items),3) for k in COSTS})
                for k in ("wall","first","second","writes_ns"):
                    xs=sorted(t[k] for t in items)
                    for q in (50,95,99,100):
                        stats[f"{k}_p{q}"]=xs[(n*q+99)//100-1] if k!="second" or stats["second_bytes"] else None
                    stats[k+"_10"]=sum(x>=10*MS for x in xs)
                stats.update(over50=sum(r["wall"]>PERIOD for r in items),
                    late=sum(t["late"] for t in items) if cadence else None,
                    heap_peak=max(t["heap"] for t in items),gc_ms=sum(t["gc_ms"] for t in items),
                    gc_count=sum(t["gc_count"] for t in items))
                yield stats


def pair(rows,extra=False):
    blocks={}
    for r in rows:
        key=(r["cadence"],r["fork"],r["index"]//4)
        arms=blocks.setdefault(key,{})
        role=r["mode"]
        require(role not in arms,"duplicate role")
        arms[role]=r
    contrasts=((0,1),(0,2),(0,3),(1,3),(2,3)) if extra else ((0,1),(2,3))
    for (cadence,fork,block),arms in sorted(blocks.items()):
        require(set(arms)==set(range(4)) and len({r["phase"] for r in arms.values()})==1,"bad quartet")
        for x,y in contrasts:
            a,b=arms[x],arms[y]
            row=dict(cadence=cadence,fork=fork,block=block,base=x,candidate=y,
                     base_index=a["index"],candidate_index=b["index"],
                     earlier=int(b["index"]<a["index"]),either_gc=int(bool(a["gc_count"] or b["gc_count"])),
                     base_slow=int(a["first"]>=10*MS),candidate_slow=int(b["first"]>=10*MS))
            row.update({k:b[k]-a[k] for k in COSTS})
            require(row["wall"]==row["first"]+row["second"]+row["outside"],"time conservation")
            yield row


def effects(pairs):
    for (cadence,x,y),items in groups(pairs,("cadence","base","candidate")):
        require(len(items)==512 and sum(r["earlier"] for r in items)==256,"order balance")
        for kind,group in (("all",items),("candidate_first",[r for r in items if r["earlier"]]),
                           ("base_first",[r for r in items if not r["earlier"]]),
                           ("no_gc",[r for r in items if not r["either_gc"]]),
                           ("both_first_below10",[r for r in items if not (r["base_slow"] or r["candidate_slow"])])):
            for k in METRICS:
                deltas=[r[k] for r in group]
                per=[fmean(r[k] for r in g) for _,g in groups(group,("fork",))]
                # Leave out a whole process and re-weight by remaining pairs.
                reduced=[fmean(r[k] for r in group if r["fork"]!=f) for f in range(8)] if len(per)>1 else []
                yield dict(cadence=cadence,base=x,candidate=y,subset=kind,metric=k,pairs=len(group),
                    negative=sum(d<0 for d in deltas),mean=round(fmean(deltas),3) if group else None,
                    median=median(deltas) if group else None,forks=len(per),lower_forks=sum(x<0 for x in per),
                    low=round(min(per),3) if per else None,high=round(max(per),3) if per else None,
                    drop_low=round(min(reduced),3) if reduced else None,drop_high=round(max(reduced),3) if reduced else None)


def save(out,name,rows):
    with (out/(name+".csv")).open("w",newline="",encoding="utf8") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(root,out):
    tables={name:[] for name in ("trials","phases","summary","pairs","effects")}
    for suite,extra in (("runs",False),("cuts",True)):
        rows,phases=load(root/suite,extra)
        pairs=list(pair(rows,extra))
        require((len(rows),len(pairs),len(phases))==(4096,5120 if extra else 2048,16),"sample coverage")
        for name,items in (("trials",rows),("phases",phases),("summary",describe(rows)),
                           ("pairs",pairs),("effects",effects(pairs))):
            tables[name].extend(dict(suite=suite,**r) for r in items)
        print(suite,"verified 8 JVMs, 1024 warmups, 4096 file cycles,",sum(r["wall"]>PERIOD for r in rows),
              "cycles over 50 ms")
    out.mkdir(exist_ok=True,parents=True)
    for name,items in tables.items():
        save(out,name,items)
    view(tables["trials"],out)


def view(rows,out):
    cols=("suite","cadence","fork","index","mode",*STAGES,"wall","lag","alloc","prior","late")
    payload=json.dumps([[t[k] for k in cols] for t in rows],separators=(",",":"))
    template=Path(__file__).with_name("sync_view.html").read_text(encoding="utf8")
    text=template.replace("__COLS__",json.dumps(cols)).replace("__ROWS__",payload)
    (out/"sync.html").write_text(text,encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.root,args.output or args.root)
