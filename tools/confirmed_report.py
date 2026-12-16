"""Audit the actual entity trace and compare four paired, ordered RegionFile paths."""
import argparse
from collections import Counter
import gzip
import json
from math import ceil
from pathlib import Path
from statistics import fmean,median

import confirmed_runs as run
import confirmed_repeat as repeat
from entity_nbt import take,number,decode
from factor_report import read,require,save
from sync_report import groups

FORKS=12
TRACES=(0,3,4)
MS=1_000_000
PERIOD=50*MS


def ms(ns):
    return round(ns/MS,6)


def orders():
    plans=[run.order(f) for f in range(FORKS)]
    for plan in plans:
        require(len(plan)==28 and sorted(plan[4:])==list(range(24)) and
                {v%4 for v in plan[:4]}==set(range(4)),"coverage")
        for i in range(4,28,4):
            require(len({v//4 for v in plan[i:i+4]})==1,"unpaired arms")
    for i in range(4,28,4):
        require(Counter(p[i]//4 for p in plans)=={m:2 for m in range(6)},"scenario position")
    for m in range(6):
        for trace in range(3):
            blocks=[[v%4 for v in p[4:] if v//4==m] for p in plans[trace::3]]
            require(all(sorted(column)==[0,1,2,3] for column in zip(*blocks)),"arm order")
            require(len({(a,b) for block in blocks for a,b in zip(block,block[1:])})==12,"directed pairs")
    return plans


def provenance(folder):
    plans=orders()
    meta=json.loads((folder/"manifest.json").read_text())
    old=json.loads((run.lab.ROOT/"experiments/36/runs/manifest.json").read_text())
    require(meta["sources"]==run.sources() and meta["input"]==run.inputs() and
            all(meta[k]==old[k] for k in ("flags","libraries","java","javac")),"trace or runtime drift")
    require(all(p.stem+".class" in meta["classes"] for p in run.JAVA) and
            meta["guards"]==run.GUARDS=="GUARDS_OK 18720 21 3","guards or classes")
    require(meta["runs"]==[dict(fork=f,trace=TRACES[f%3],order=p,result="REPLAY_OK 28 7280")
            for f,p in enumerate(plans)],"trial order")
    require(meta["files"]=={f"{f}/{k}.csv":run.lab.digest(folder/str(f)/(k+".csv"))
            for f in range(FORKS) for k in ("windows","batches")},"raw files")


def reference(trace):
    folder=run.RAW/str(trace)
    ticks={s["tick"]:s for s in read(folder/"ticks.csv")}
    counts={}
    prior={}
    peak=[0,0]
    with gzip.open(folder/"records.gz") as src:
        for w in read(folder/"writes.csv"):
            raw=take(src,number(src))
            frame=take(src,w["size"])
            take(src,8192)
            require(decode(frame)==raw,"wrong source frame")
            s=ticks[w["tick"]]
            m,r=s["mode"],s["row"]
            item=counts.setdefault((m,r),dict(same=0,payload=0,changed=0,slots=set()))
            k=w["slot"]
            require(k not in item["slots"],"duplicate slot")
            if r==0 and not item["slots"]:
                prior.clear()
                peak=[0,0]
            item["slots"].add(k)
            same=k in prior and raw==prior[k][0]
            require(not same or frame==prior[k][1],"non-deterministic frame")
            item["same"]+=same
            item["payload"]+=len(frame)
            if not same:
                item["changed"]+=len(frame)
            prior[k]=(raw,frame)
            live=sum(len(a) for a,b in prior.values())
            both=live+sum(len(b) for a,b in prior.values())
            peak=[max(peak[0],live),max(peak[1],both)]
            item.update(live=live,both=both,peak=peak[0],peak_both=peak[1])
        require(not src.read(1) and len(counts)==78 and
                all(t["slots"]==set(range(20)) for t in counts.values()),"reference completeness")
    return counts


def audit(row,prev,ref):
    m,r,arm=row["mode"],row["row"],row["arm"]
    hits=ref["same"] if arm else 0
    keep=hits if arm>=2 else 0
    skip=row["skip"]
    require(row["hits"]==hits and 0<=skip<=keep and (arm==3 or not skip),"cache decision")
    require(row["lo"]<=row["hi"] and (not prev or row["lo"]>=prev["hi"]),"clock reversal")
    if arm==3 and hits:
        if prev["hi"]<row["lo"]:
            require(not skip,"missed time advance")
        if prev["lo"]==row["hi"]:
            require(skip==hits,"redundant same-second header")
    payload=ref["changed"] if arm>=2 else ref["payload"]
    require(row["data"]==20-keep and row["heads"]==20-skip and row["bytes"]==payload+8192*(20-skip),
            "write count or byte mismatch")
    require(row["forces"]==int(r==0 or m>=3) and
            all(row[a] or not row[b] for a,b in (("data","data_ns"),("heads","head_ns"),("forces","force_ns"))),
            "force boundary or empty timings")
    live=(0,ref["both"],ref["live"],ref["live"])[arm]
    peak=(0,ref["peak_both"],ref["peak"],ref["peak"])[arm]
    require(row["retained"]==live and row["peak"]==peak,"cache bytes")
    require(all(v>=0 or k=="window" for k,v in row.items()) and
            row["work"]>=row["data_ns"]+row["head_ns"]+row["force_ns"],"invalid work or I/O")
    if prev and row["window"]>=0:
        require(row["late"]+PERIOD>=prev["late"]+prev["work"],"overlapping serial writer")


def stats(rows):
    times=sorted(r["work"] for r in rows)
    def pct(k):
        return ms(times[ceil(k*len(times)/100)-1])
    def avg(k):
        return fmean(r[k] for r in rows)
    return dict(n=len(rows),mean_ms=ms(fmean(times)),p50_ms=pct(50),p95_ms=pct(95),p99_ms=pct(99),
                over50=sum(t>PERIOD for t in times),over50_pct=round(100*sum(t>PERIOD for t in times)/len(rows),3),
                late50=sum(r["late"]+r["work"]>PERIOD for r in rows),max_late_ms=ms(max(r["late"] for r in rows)),
                data_ms=ms(avg("data_ns")),head_ms=ms(avg("head_ns")),force_ms=ms(avg("force_ns")),
                other_ms=ms(fmean(times)-sum(avg(k) for k in ("data_ns","head_ns","force_ns"))),
                cpu_ms=ms(avg("cpu")),alloc_B=round(avg("alloc")),heap_peak_B=max(r["heap"] for r in rows),
                cache_peak_B=max(r["peak"] for r in rows),written_B=round(avg("bytes"),2),
                **{k:sum(r[k] for r in rows) for k in ("hits","skip","data","heads","forces")})


def load(folder,f,ref,plan=None,trace=None):
    batches=read(folder/str(f)/"batches.csv")
    windows=read(folder/str(f)/"windows.csv")
    require(len(windows)==28 and len(batches)==364,"incomplete JVM")
    active=[]
    summaries=[]
    for j,code in enumerate(run.order(f) if plan is None else plan):
        w=windows[j]
        mode,arm=divmod(code,4)
        key=(j-4,mode,arm)
        require(tuple(w[k] for k in ("window","mode","arm"))==key and w["length"]%4096==0 and
                w["length"]>=22*4096 and all(v>=0 or k=="window" for k,v in w.items()) and
                w["tail_ns"]>=w["final_force_ns"] and (mode<3 or not w["final_force_ns"]),"window")
        batch=batches[j*13:(j+1)*13]
        prev=None
        for r,s in enumerate(batch):
            require(tuple(s[k] for k in ("window","mode","arm","row"))==(*key,r),"batch order")
            audit(s,prev,ref[mode,r])
            prev=s
        if j<4:
            continue
        work=batch[1:]
        active.extend(work)
        cost=sum(r["work"] for r in batch)+w["open_ns"]+w["tail_ns"]+w["close_ns"]
        summaries.append(dict(fork=f,trace=TRACES[f%3] if trace is None else trace,
                         window=j-4,mode=mode,arm=arm,**stats(work),
                         prime_ms=ms(batch[0]["work"]),open_ms=ms(w["open_ns"]),tail_ms=ms(w["tail_ns"]),
                         close_ms=ms(w["close_ns"]),total_ms=ms(cost),gc_ms=w["gc_ms"],gc_count=w["gc_count"]))
    return active,summaries

def comparisons(windows):
    pairs=[]
    for (f,m),block in groups(windows,["fork","mode"]):
        index={w["arm"]:w for w in block}
        require(set(index)==set(range(4)),"missing arm")
        for a,b in ((0,1),(0,2),(0,3),(1,2),(2,3)):
            x,y=index[a],index[b]
            pairs.append(dict(fork=f,mode=m,base=a,arm=b,saved_ms=round(x["mean_ms"]-y["mean_ms"],6),
                              total_saved_ms=round(x["total_ms"]-y["total_ms"],6),
                              cpu_saved_ms=round(x["cpu_ms"]-y["cpu_ms"],6),
                              extra_alloc_B=y["alloc_B"]-x["alloc_B"]))
    effects=[]
    for (m,a,b),block in groups(pairs,["mode","base","arm"]):
        ds=[r["saved_ms"] for r in block]
        require(len(ds)==FORKS,"process count")
        leave=[fmean(ds[:i]+ds[i+1:]) for i in range(len(ds))]
        base=fmean(w["mean_ms"] for w in windows if w["mode"]==m and w["arm"]==a)
        effects.append(dict(mode=m,base=a,arm=b,n=len(ds),wins=sum(d>0 for d in ds),
                   saved_ms=round(fmean(ds),6),saved_pct=round(100*fmean(ds)/base,2),
                   median_ms=round(median(ds),6),min_ms=min(ds),max_ms=max(ds),
                   leave_min_ms=round(min(leave),6),leave_max_ms=round(max(leave),6),
                   total_saved_ms=round(fmean(r["total_saved_ms"] for r in block),6),
                   total_wins=sum(r["total_saved_ms"]>0 for r in block),
                   cpu_saved_ms=round(fmean(r["cpu_saved_ms"] for r in block),6),
                   extra_alloc_B=round(fmean(r["extra_alloc_B"] for r in block))))
    return pairs,effects


def tables(folder):
    refs={trace:reference(trace) for trace in TRACES}
    active=[]
    windows=[]
    for f in range(FORKS):
        a,w=load(folder,f,refs[TRACES[f%3]])
        active.extend(a)
        windows.extend(w)
    summary=[dict(mode=m,arm=arm,maximum_ms=ms(max(r["work"] for r in rows)),**stats(rows))
             for (m,arm),rows in groups(active,["mode","arm"])]
    pairs,effects=comparisons(windows)
    # Compare the two possible outcomes for the clock-aware hit path separately.
    cuts=[]
    for (m,advance),rows in groups([dict(r,advance=int(r["heads"]>r["data"]))
                                    for r in active if r["arm"]==3 and r["hits"]],["mode","advance"]):
        cuts.append(dict(mode=m,advance=advance,**stats(rows)))
    return dict(summary=summary,windows=windows,pairs=pairs,effects=effects,seconds=cuts)


def focused(root):
    folder=root/"repeat"
    meta=json.loads((folder/"manifest.json").read_text())
    plans=[repeat.plan(f) for f in range(4)]
    require(meta["script"]==run.lab.digest(Path(repeat.__file__)) and
            meta["main"]==run.lab.digest(root/"runs/manifest.json") and meta["trace"]==4 and
            meta["orders"]==plans and plans[0][:8]==run.order(2)[:8],"repeat provenance")
    for i in range(4):
        require(Counter(v for p in plans for v in p[4+i::4])=={v:6 for v in range(8,12)},"repeat balance")
    require(meta["files"]=={f"{f}/{k}.csv":run.lab.digest(folder/str(f)/(k+".csv"))
            for f in range(4) for k in ("windows","batches")},"repeat files")
    ref=reference(4)
    out=[]
    all_rows=[]
    for f,p in enumerate(plans):
        rows,_=load(folder,f,ref,p,4)
        all_rows.extend(rows)
        for (arm,),a in groups(rows,["arm"]):
            out.append(dict(fork=f,arm=arm,maximum_ms=ms(max(s["work"] for s in a)),**stats(a)))
    for (arm,),a in groups(all_rows,["arm"]):
        out.append(dict(fork=-1,arm=arm,maximum_ms=ms(max(s["work"] for s in a)),**stats(a)))
    return out


def report(root,out):
    folder=root/"runs"
    provenance(folder)
    result=tables(folder)
    result["repeat"]=focused(root)
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in result.items():
        save(out,name,rows)
    page=Path(__file__).with_name("confirmed_view.html").read_text(encoding="utf8")
    view={k:result[k] for k in ("summary","effects","seconds")}
    (out/"confirmed.html").write_text(page.replace("__DATA__",json.dumps(view,separators=(",",":"))),
                                      encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    report(args.root,args.output)
