"""Experiment 24. Section reuse during continuous saves with fixed dual precompression."""
import argparse
import json
from pathlib import Path
from statistics import fmean, median
import zipfile

import reuse_runs as q
import threads_report as io
from deadline_report import require, write
from queue_report import read, summarize, FIELDS
from capacity_report import COUNT, LENGTH

FORKS=6
WINDOWS=4
SIZE=40
ORDERS=("0110","1001","1001","0110","0110","1001")
CLOCKS=("level_start","level_stop","level_cpu")
COUNTERS=("calls","blocks","biomes","section_alloc")
TICK_COSTS=("serialize","metadata","compress","replace","level_cpu","level_overlap","remaining",*COUNTERS)
# io.analyze_window reports sums for these fields. Pair them as costs per batch.
BATCH_COSTS=("mailbox_cpu","mailbox_alloc","prep_cpu","prep_alloc","prep_wait","prep_encode",
             "prep_snapshot","prep_validate","region")
METRICS=("mean","cpu","alloc","p95","p99","elapsed","tail","latency","peak","crossings",
         "gc_ms","over50",*TICK_COSTS,*BATCH_COSTS)


def mode(f,p):
    return int(ORDERS[f][p])


def provenance(folder,runner=q,forks=FORKS):
    meta=json.loads((folder/"manifest.json").read_text())
    seed=meta["seed"]
    require(meta["sources"]==runner.sources() and meta["flags"]==runner.lab.FLAGS and seed["properties"]==runner.t.PROPS
            and seed["java"]==json.loads(runner.t.PREV.read_text())["java"],"source or runtime drift")
    require(all(meta["sources"][name]==value for name,value in seed["sources"].items()),"generator drift")
    require(meta["classes"]["research/deadlines/Barrels.class"]==seed["classes"]["research/deadlines/Barrels.class"],
            "fixture class")
    with zipfile.ZipFile(runner.SNAP) as z:
        require(json.loads(z.read("seed.json"))==seed,"fixture changed")
    names=["prep.csv","contracts.txt","other.csv","preflight.csv",
           *(f"{prefix}{j}.csv" for prefix in ("ticks","writes") for j in range(WINDOWS))]
    require(meta["files"]=={f"{f}/{s}":runner.lab.digest(folder/str(f)/s) for f in range(forks) for s in names},"files")
    require(meta["checked"]==[f"1022,{f}" for f in range(forks)],"checkpoint time or fork")


def level_overlap(t,writes):
    # Exact intersection with the file call. Region writes are sequential, including older batches.
    begin,end=t["level_start"],t["level_stop"]
    return sum(max(0,min(end,w["file_stop"])-max(begin,w["file_start"])) for w in writes)


def replay_slots(writes,prep):
    """Unique targets in one serial mailbox. Release runs before the next offer after write returns."""
    require(not any(prep[k] for k in ("merged","invalid","oversized","rejected")),"unexpected slot path")
    live=[]
    high=packed=0
    skipped=[]
    for w in writes:
        live=[x for x in live if x["leave"]>w["offer_begin"]]
        if len(live)==io.LIMIT:
            skipped.append(w)
        else:
            live.append(w)
            high=max(high,len(live))
            packed+=w["zlib"]
    require((high,len(skipped),packed)==(prep["high"],prep["full"],prep["packed"]),"slot replay")
    return skipped


def plan(f,p):
    return f//2,mode(f,p),2


def analyze(ticks,writes,other,f,p,prep,preflight,schedule=plan):
    layout,enabled,threads=schedule(f,p)
    rows,batches,s=io.analyze_window(ticks,writes,other,f,p,prep,layout=layout,size=SIZE,threads=threads)
    require(s["inversions"]==0,"write completion order")
    skipped=replay_slots(writes,prep) if threads else []
    for t in rows:
        require(t["reuse"]==enabled,"order")
        if t["row"]<0:
            require(not any(t[k] for k in (*CLOCKS,*COUNTERS)),"unexpected work during drain")
        else:
            require(t["calls"]==48*SIZE and 0<t["section_alloc"]<=t["alloc"],"section accounting")
            require(all(v<=23*SIZE*enabled for v in (t["blocks"],t["biomes"])),"impossible hit count")
            require(t["save_start"]<=t["level_start"]<t["level_stop"]<=t["save_end"] and
                    t["compress"]==t["level_stop"]-t["level_start"],"metadata trace")
        t["level_overlap"]=level_overlap(t,writes)
        require(t["overlap_floor"]<=t["level_overlap"]<=min(t["compress"],t["region_overlap"]),"overlap")
        t["remaining"]=t["wall"]-t["serialize"]-t["metadata"]
    for b in batches:
        b["reuse"]=enabled
        b["slot_full"]=sum(w["row"]==b["row"] for w in skipped)
    s["reuse"]=enabled
    for k in ("calls","blocks","biomes"):
        hits=sum(t[k] for t in rows)
        require(hits==preflight[k]*(1 if k=="calls" else enabled),"preflight drift "+k)
    for k in TICK_COSTS:
        value=sum(t[k] for t in rows[:COUNT])
        if k in s:
            require(value==s[k],"window cost "+k)
        s[k]=value
    return rows,batches,s,skipped


def measure(folder,f,schedule=plan):
    path=folder/str(f)
    prep=io.read_cost(path/"prep.csv")
    require(len(prep)==9+WINDOWS,"setup and measured windows")
    io.guards(prep[:9])
    require("reopen OK" in (path/"contracts.txt").read_text(),"contracts")
    checks=read(path/"preflight.csv")
    require(len(checks)==1 and checks[0]["chunks"]==SIZE*COUNT and checks[0]["calls"]==48*SIZE*COUNT
            and min(checks[0]["blocks"],checks[0]["biomes"])>0,"preflight")
    other=read(path/"other.csv")
    count=0
    seen=None
    for p in range(WINDOWS):
        start=260+250*p
        bg=[w for w in other if start<=w["tick"]<start+LENGTH]
        count+=len(bg)
        writes=read(path/f"writes{p}.csv")
        t,b,s,skipped=analyze(read(path/f"ticks{p}.csv"),writes,bg,f,p,prep[p+9],checks[0],schedule)
        order=[(w["row"],w["x"],w["z"],w["palettes"]) for w in writes]
        require(seen is None or seen==order,"order or palette drift")
        seen=order
        yield t,b,s,[dict(fork=f,phase=p,**w) for w in bg],skipped
    require(count==len(other),"background outside windows")


def diff(a,b):
    require(a["reuse"]==0 and b["reuse"]==1,"pair direction")
    return {k:round((a[k]-b[k])/(COUNT if k in TICK_COSTS+BATCH_COSTS else 1),3) for k in METRICS}


def compare(windows):
    by_id={(w["fork"],w["phase"]):w for w in windows}
    require(len(by_id)==len(windows)==FORKS*WINDOWS,"window count")
    for f in range(FORKS):
        for p in range(WINDOWS):
            require((f,p) in by_id and by_id[f,p]["reuse"]==mode(f,p),"window plan")
    pairs=[]
    matched=[]
    for f in range(FORKS):
        for p in (0,2):
            raw=p+mode(f,p)
            reuse=p+1-mode(f,p)
            pairs.append(dict(fork=f,raw_phase=raw,reuse_phase=reuse,**diff(by_id[f,raw],by_id[f,reuse])))
        if f%2==0:
            for p in range(WINDOWS):
                raw=f+mode(f,p)
                reuse=f+1-mode(f,p)
                matched.append(dict(phase=p,raw_fork=raw,reuse_fork=reuse,**diff(by_id[raw,p],by_id[reuse,p])))
    return pairs,matched


def count_ticks(ticks,pairs,matched):
    # Aligned by request batch, not by sorting wall times.
    by_id={(t["fork"],t["phase"],t["row"]):t for t in ticks if t["row"]>=0}
    for r in pairs+matched:
        raw=(r.get("raw_fork",r.get("fork")),r.get("raw_phase",r.get("phase")))
        reuse=(r.get("reuse_fork",r.get("fork")),r.get("reuse_phase",r.get("phase")))
        for key in ("wall","alloc","serialize"):
            r[key+"_wins"]=sum(by_id[(*raw,i)][key]>by_id[(*reuse,i)][key] for i in range(COUNT))


def summarize_pairs(pairs):
    # Keep the two paired observations together when dropping a JVM.
    forks=[]
    for f in range(FORKS):
        group=[r for r in pairs if r["fork"]==f]
        require(len(group)==2 and {r["raw_phase"] for r in group}=={p for p in range(WINDOWS) if not mode(f,p)},
                "fork pairs")
        forks.append(dict(fork=f,order=ORDERS[f],**{k:round(fmean(r[k] for r in group),3) for k in METRICS}))
    stats=[]
    for k in METRICS:
        values=[r[k] for r in forks]
        loo=[fmean(values[:i]+values[i+1:]) for i in range(FORKS)]
        stats.append(dict(metric=k,wins=sum(v>0 for v in values),mean=round(fmean(values),3),
                          median=round(median(values),3),min_drop_one=round(min(loo),3),max_drop_one=round(max(loo),3)))
    return forks,stats


def summary(ticks,windows,*,column="reuse",modes=(0,1)):
    result=[]
    for mode_id in modes:
        group=[s for s in windows if s[column]==mode_id]
        for scope in ("save","drain"):
            ts=[t for t in ticks if t[column]==mode_id and (t["row"]>=0)==(scope=="save")]
            r={column:mode_id,"scope":scope,**dict(zip(FIELDS,summarize(ts)))}
            r.update(over50=sum(t["wall"]>50_000_000 for t in ts),
                     **{k:sum(t[k] for t in ts) for k in ("gc_ms","waited_ms","blocked_ms")})
            if scope=="save":
                r.update({k:round(fmean(t[k] for t in ts),2) for k in TICK_COSTS})
                r.update({k:round(fmean(s[k] for s in group)/COUNT,2) for k in BATCH_COSTS})
                r.update({k:round(fmean(s[k] for s in group),2) for k in ("tail","elapsed","gap","latency")})
                r.update({k:sum(s[k] for s in group) for k in ("crossings","growing","prep_used","prep_full")})
                r.update(peak=max(s["peak"] for s in group),slots=max(s["prep_high"] for s in group))
            result.append(r)
    return result


def report(folder,out):
    provenance(folder)
    windows,batches,ticks,other,fallback=[],[],[],[],[]
    for f in range(FORKS):
        if f%2:
            q.check_pair(folder,f)
        for t,b,s,bg,skipped in measure(folder,f):
            windows.append(s)
            ticks.extend(t)
            batches.extend(b)
            other.extend(bg)
            for w in skipped:
                fallback.append(dict(fork=f,reuse=s["reuse"],phase=s["phase"],tick=t[w["row"]]["tick"],
                                     **{k:w[k] for k in ("row","x","z","request","offer_begin","leave","done","zlib")},
                                     latency=w["done"]-w["request"]))
    pairs,matched=compare(windows)
    count_ticks(ticks,pairs,matched)
    forks,sensitivity=summarize_pairs(pairs)
    stats=summary(ticks,windows)
    out.mkdir(parents=True,exist_ok=True)
    for name,items in [("windows",windows),("ticks",ticks),("batches",batches),("pairs",pairs),
                       ("matched",matched),("forks",forks),("sensitivity",sensitivity),("summary",stats)]:
        fields=items[0].keys()
        write(out,name+".csv",fields,[[r.get(k) for k in fields] for r in items])
    write(out,"other.csv",["fork","phase","tick","triggered","x","z","request","submit","enter","leave","done"],
          [r.values() for r in other])
    write(out,"fallback.csv",["fork","reuse","phase","tick","row","x","z","request","offer_begin","leave","done",
                              "zlib","latency"],[r.values() for r in fallback])
    spikes=sorted((t for t in ticks if t["wall"]>50_000_000),key=lambda t:-t["wall"])
    fields=("fork","phase","reuse","tick","row","wall","cpu","serialize","metadata","compress","replace",
            "level_cpu","level_overlap","region_overlap","gc_ms","waited_ms","blocked_ms","pending")
    write(out,"spikes.csv",fields,[[t[k] for k in fields] for t in spikes])
    keys=("fork","phase","tick","row","wall","serialize","metadata","remaining","compress","level_overlap",
          "alloc","pending","gc_ms")
    data=dict(windows=windows,summary=stats,pairs=pairs,matched=matched,
              ticks=[{k:t[k] for k in keys} for t in ticks if t["row"]>=0])
    template=Path(__file__).with_name("reuse_view.html").read_text(encoding="utf8")
    (out/"reuse.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                 encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(batches),"batches,",sum(s["writes"] for s in windows),
          "writes and",len(other),"other submissions")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
