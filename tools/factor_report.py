"""Experiment 25. Within-process and input-matched effects in the 2x2 chunk save trial."""
import argparse
from collections import Counter
from itertools import permutations
import json
from pathlib import Path
from statistics import fmean, median

import factor_runs as q
import reuse_report as common
from deadline_report import require, write
from queue_report import read
from capacity_report import COUNT

# Independent of the shift calculation in the server. Bit 0 is reuse and bit 1 is precompression.
ORDERS=("0132","3021","1203","2310","2310","1203","3021","0132")
FORKS=len(ORDERS)
PATHS=range(4)
# Reduction from the first state to the second. The interaction is the additional
# reduction beyond the sum of the two individual reductions, in the original units.
CONTRASTS={
    "0-1":(1,-1,0,0), "2-3":(0,0,1,-1),
    "0-2":(1,0,-1,0), "1-3":(0,1,0,-1),
    "0-3":(1,0,0,-1), "interaction":(-1,1,1,-1)
}
TOTALS=(*common.TICK_COSTS,*common.BATCH_COSTS,"serial")
METRICS=(*common.METRICS,"serial","growing","prep_full","gap","end_pending","latency95")
SPIKE_FIELDS=("fork","phase","path","tick","row","wall","cpu","serialize","metadata","compress","replace",
              "level_cpu","level_overlap","region_overlap","gc_ms","waited_ms","blocked_ms","pending")
PEER_FIELDS=("layout",*SPIKE_FIELDS,"older_overlap","current_overlap","overlaps","largest_overlap",
             "largest_row","x","z","region_time","zlib")
FALLBACK_FIELDS=("fork","phase","path","tick","row","x","z","request","offer_begin","leave","done","zlib","latency")


def plan(f,p):
    state=int(ORDERS[f][p])
    return f%2,state&1,state&2


def balance(orders):
    require(len(orders)==8,"eight forks")
    for layout in (0,1):
        paths=[tuple(map(int,s)) for s in orders[layout::2]]
        require(all(sorted(row)==list(PATHS) for row in paths),"path count")
        require(all(sorted(col)==list(PATHS) for col in zip(*paths)),"phase balance")
        transitions=Counter(edge for row in paths for edge in zip(row,row[1:]))
        require(transitions==Counter(permutations(PATHS,2)),"predecessor balance")


def check_mailbox(writes,skipped):
    # The earlier replay predicts which requests overflow. The probe measures the
    # actual counter delta across each mailbox registration, including the disabled arm.
    require(all(w["slot_full"] in (0,1) for w in writes),"bad slot flag")
    require([w for w in writes if w["slot_full"]]==skipped,"slot flags disagree with replay")
    intervals=sorted((w[begin],w[end]) for w in writes
                     for begin,end in (("offer_begin","offer_end"),("enter","leave")))
    require(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),"overlapping mailbox intervals")


def overlaps(t,writes):
    """Attribute the intersection with writeCompressed to earlier vs current requests."""
    total=older=count=largest=0
    peak={}
    for w in writes:
        shared=min(t["level_stop"],w["file_stop"])-max(t["level_start"],w["file_start"])
        if shared<=0:
            continue
        require(0<=w["row"]<=t["row"],"overlap with a future batch")
        total+=shared
        count+=1
        if w["row"]<t["row"]:
            older+=shared
        if shared>largest:
            largest=shared
            peak=dict(largest_row=w["row"],x=w["x"],z=w["z"],zlib=w["zlib"],
                      region_time=w["file_stop"]-w["file_start"])
    require(total==t["level_overlap"],"incomplete attribution")
    return dict(older_overlap=older,current_overlap=total-older,overlaps=count,largest_overlap=largest,**peak)


def peers(folder,ticks,spikes):
    # Keep the other three arms for every slow input, even when one of them was slow too.
    affected={(s["layout"],s["phase"],s["row"]) for s in spikes if s["row"]>=0}
    result=[]
    files={}
    for t in ticks:
        if (t["layout"],t["phase"],t["row"]) in affected:
            src=folder/str(t["fork"])/f'writes{t["phase"]}.csv'
            if src not in files:
                files[src]=read(src)
            result.append(dict(t,**overlaps(t,files[src])))
    require(len(result)==4*len(affected),"missing spike peer")
    return sorted(result,key=lambda t:(t["layout"],t["phase"],t["row"],t["path"]))


def measure(folder,f):
    if f>=2:
        q.check_input(folder,f)
    for t,b,w,bg,skipped in common.measure(folder,f,plan):
        p=w["phase"]
        check_mailbox(read(folder/str(f)/f"writes{p}.csv"),skipped)
        path=w["threads"]+w["reuse"]
        require(path==int(ORDERS[f][p]),"wrong arm")
        for row in [w,*t,*b,*bg]:
            row.update(layout=f%2,path=path)
        # These two intervals are disjoint within the single target mailbox.
        w["serial"]=w["worker"]+w["offer"]
        require(w["serial"]<=w["elapsed"],"serial time outside window")
        falls=[dict(fork=f,phase=p,path=path,tick=t[r["row"]]["tick"],latency=r["done"]-r["request"],
                    **{k:r[k] for k in ("row","x","z","request","offer_begin","leave","done","zlib")})
               for r in skipped]
        yield t,b,w,bg,falls


def groups(windows):
    require(len(windows)==FORKS*4,"window count")
    seen=set()
    grouped={}
    for w in windows:
        f,p,path=w["fork"],w["phase"],w["path"]
        require(f in range(FORKS) and p in PATHS and (f,p) not in seen and w["layout"]==f%2
                and path==int(ORDERS[f][p]),"window assignment")
        seen.add((f,p))
        for key in (("fork",f),("matched",4*w["layout"]+p)):
            block=grouped.setdefault(key,{})
            require(path not in block,"duplicate path")
            block[path]=w
    for (kind,index),block in sorted(grouped.items()):
        require(set(block)==set(PATHS),"incomplete block")
        yield kind,index,[block[i] for i in PATHS]


def contrast(block,weights):
    return {k:round(sum(coef*w[k] for coef,w in zip(weights,block))/(COUNT if k in TOTALS else 1),4)
            for k in METRICS}


def compare(windows,ticks):
    by_id={(t["fork"],t["phase"],t["row"]):t for t in ticks if t["row"]>=0}
    require(len(by_id)==FORKS*4*COUNT,"tick count")
    deltas=[]
    for kind,i,block in groups(windows):
        for label,weights in CONTRASTS.items():
            record=dict(group=kind,index=i,contrast=label,
                        **{f"fork_{j}":w["fork"] for j,w in enumerate(block)},
                        **{f"phase_{j}":w["phase"] for j,w in enumerate(block)},
                        **contrast(block,weights))
            if label!="interaction":
                a,b=(block[int(x)] for x in label.split("-"))
                for k in ("wall","serialize","alloc"):
                    record[k+"_wins"]=sum(by_id[a["fork"],a["phase"],r][k]>by_id[b["fork"],b["phase"],r][k]
                                          for r in range(COUNT))
            deltas.append(record)
    return deltas


def effects(deltas):
    result=[]
    for kind in ("fork","matched"):
        for label in CONTRASTS:
            rows=[r for r in deltas if r["group"]==kind and r["contrast"]==label]
            require(sorted(r["index"] for r in rows)==list(range(8)),"contrast count")
            for k in METRICS:
                v=[r[k] for r in rows]
                # Only the within-fork grouping removes an entire JVM.
                omit=[fmean(v[:i]+v[i+1:]) for i in range(len(v))] if kind=="fork" else []
                result.append(dict(group=kind,contrast=label,metric=k,positive=sum(x>0 for x in v),
                                   mean=round(fmean(v),4),median=round(median(v),4),
                                   min_drop_fork=round(min(omit),4) if omit else None,
                                   max_drop_fork=round(max(omit),4) if omit else None))
    return result


def summary(ticks,windows):
    results=common.summary(ticks,windows,column="path",modes=PATHS)
    for row in results:
        if row["scope"]=="save":
            g=[w for w in windows if w["path"]==row["path"]]
            row.update(serial=round(fmean(w["serial"] for w in g)/COUNT,2),
                       over_budget=sum(w["serial"]>COUNT*50_000_000 for w in g))
    return results


def save(out,name,rows,fields=None):
    if fields is None:
        fields=rows[0].keys()
    write(out,name+".csv",fields,[[r.get(k) for k in fields] for r in rows])


def report(folder,out):
    balance(ORDERS)
    common.provenance(folder,q,FORKS)
    ticks,batches,windows,other,fallback=[],[],[],[],[]
    for f in range(FORKS):
        for t,b,w,bg,skipped in measure(folder,f):
            ticks.extend(t)
            batches.extend(b)
            windows.append(w)
            other.extend(bg)
            fallback.extend(skipped)
    deltas=compare(windows,ticks)
    stats=summary(ticks,windows)
    sensitivity=effects(deltas)
    spikes=sorted((t for t in ticks if t["wall"]>50_000_000),key=lambda t:-t["wall"])
    out.mkdir(parents=True,exist_ok=True)
    for name,items in (("ticks",ticks),("batches",batches),("windows",windows),("summary",stats),
                       ("contrasts",deltas),("effects",sensitivity)):
        save(out,name,items)
    save(out,"other",other,("fork","phase","layout","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    save(out,"fallback",fallback,FALLBACK_FIELDS)
    save(out,"spikes",spikes,SPIKE_FIELDS)
    save(out,"peers",peers(folder,ticks,spikes),PEER_FIELDS)
    keys=("fork","phase","row","prior","prior_age","width","pending_end","slot_full","wall")
    data=dict(windows=windows,summary=stats,batches=[{k:b[k] for k in keys} for b in batches])
    template=Path(__file__).with_name("factor_view.html").read_text(encoding="utf8")
    (out/"factor.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                  encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(batches),"batches,",sum(w["writes"] for w in windows),
          "writes,",len(fallback),"fallbacks and",len(other),"other submissions")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
