"""Experiment 20. Validate fixed-rate saves and separate storage time from file updates."""
import argparse
import json
from pathlib import Path
import re
from statistics import fmean, median
import zipfile

from deadline_report import require, write
from queue_report import read, check_io, backlog, timeline, summarize, FIELDS, EXTRA
import capacity_runs as q

SIZES=(16,24,28,32,40,-24)
ORDERS=((16,32,-24,24,40,28),(28,40,24,-24,32,16),
        (24,40,28,16,32,-24),(-24,32,16,28,40,24))
COUNT=12
LENGTH=72


def targets(fork,size):
    """Six nested subsets of 80 positions, split into two batches per subset."""
    widths=(size,size) if size>0 else (40,8)
    for pair in range(6):
        points=[(192+(5*(i//16)+3*(i%16)+8*fork)%32,200+i%16)
                for i in range(80*pair,80*pair+sum(widths))]
        yield set(points[:widths[0]])
        yield set(points[widths[0]:])


def provenance(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    seed=meta["seed"]
    require(meta["sources"]==q.sources() and meta["flags"]==q.lab.FLAGS and seed["properties"]==q.t.PROPS
            and seed["java"]==json.loads(q.t.PREV.read_text())["java"],"source or runtime drift")
    require(all(meta["sources"][name]==value for name,value in seed["sources"].items()),"generator drift")
    require(meta["classes"]["research/deadlines/Barrels.class"]==seed["classes"]["research/deadlines/Barrels.class"],
            "fixture class changed")
    with zipfile.ZipFile(q.SNAP) as z:
        require(json.loads(z.read("seed.json"))==seed,"fixture changed")
    names=["other.csv",*(f"{prefix}{j}.csv" for prefix in ("ticks","writes") for j in range(6))]
    require(meta["files"]=={f"{f}/{s}":q.lab.digest(folder/str(f)/s) for f in range(4) for s in names},"files")
    require(len(meta["checked"])==4,"reloads")
    for f,token in enumerate(meta["checked"]):
        game,fork=map(int,token.split(","))
        require(fork==f and game>1510,"checkpoint")
    return meta


def validate(ticks,writes,other,f,p):
    size=ORDERS[f][p]
    groups=list(targets(f,size))
    require((len(ticks),len(writes))==(LENGTH,COUNT*abs(size)),"sample count")
    cursor=0
    stop=0
    for i,t in enumerate(ticks):
        row=i if i<COUNT else -1
        require((t["phase"],t["size"],t["tick"],t["offset"],t["row"])==
                (p,size,260+p*250+i,i,row),t)
        require(stop<=t["begin"]<t["finish"] and
                all(v>=0 for k,v in t.items() if k not in ("row","size")),t)
        stop=t["finish"]
        n=0 if row<0 else len(groups[i])
        require(t["dirty"]==t["submitted"]==n and t["blocked"]==t["left"]==0,t)
        bg=[w for w in other if w["tick"]==t["tick"]]
        for w in bg:
            check_io(w)
            require(w["triggered"] in (0,1) and t["begin"]<=w["request"]<=w["submit"]<=stop
                    and not (192<=w["x"]<224 and 200<=w["z"]<216),w)
            if w["triggered"]:
                require(t["save_start"]<=w["request"]<=w["submit"]<=t["save_end"],w)
        require(t["serialized"]==n+sum(w["triggered"] for w in bg),t)
        if row<0:
            require(all(t[k]==0 for k in ("change","save_start","save_end",*EXTRA)),t)
            continue
        require(t["begin"]+t["change"]<=t["save_start"]<=t["save_end"]<=stop and
                t["save_end"]-t["save_start"]>=t["levels"]+t["metadata"]+t["players"] and
                t["levels"]>=t["maps"]>=t["serialize"] and t["metadata"]>=t["file"]>=t["compress"]+t["replace"],t)
        group=writes[cursor:cursor+n]
        cursor+=n
        require({(w["x"],w["z"]) for w in group}==groups[i],"missing or duplicate chunk")
        last=t["save_start"]
        for w in group:
            check_io(w)
            require((w["phase"],w["size"],w["row"])==(p,size,row) and
                    last<=w["request"]<=w["submit"]<=t["save_end"] and w["done"]<=ticks[-1]["finish"],w)
            require(all(re.fullmatch("[0-9a-f]{64}",w[k]) for k in ("palettes","full")),w)
            require(w["enter"]<=w["file_start"]<=w["file_stop"]<=w["leave"] and
                    0<w["zlib"]<256*4096,"storage trace")
            last=w["submit"]


def growing(batches,counts,size):
    first=batches[:4]
    last=batches[-4:]
    delta=median(r["prior"] for r in last)-median(r["prior"] for r in first)
    age=median(r["prior_age"] for r in last)-median(r["prior_age"] for r in first)
    lo,hi=batches[6]["first_request"],batches[-1]["first_request"]
    floor=min(n for t,n in counts if lo<=t<hi)
    return delta,age,floor,int(floor>0 and delta>=abs(size) and age>0)


def deadline(writes,cut):
    """Serial replay bound at cut. Inputs are earlier submissions, in request order."""
    # Every suffix has only cut - request available. A work-conserving FIFO
    # achieves the maximum of the suffix deficits, clamped at zero.
    work=before=residual=0
    fraction=0.0
    for w in reversed(writes):
        work+=w["leave"]-w["enter"]
        before+=w["file_start"]-w["enter"]
        deficit=work-(cut-w["request"])
        residual=max(residual,deficit)
        if deficit>0:
            fraction=max(fraction,deficit/before if before else float("inf"))
    return residual,fraction


def analyze(ticks,writes,other,f,p):
    validate(ticks,writes,other,f,p)
    size=ORDERS[f][p]
    counts=timeline(writes)
    rows=[]
    finished=0
    completed=sorted(w["done"] for w in writes)
    for tick in ticks:
        t=tick.copy()
        t["fork"]=f
        t["wall"]=t["finish"]-t["begin"]
        t["save"]=t["save_end"]-t["save_start"]
        end=t["finish"]
        next_done=sum(d<=end for d in completed)
        t["completed_since_previous"]=next_done-finished
        finished=next_done
        t["pending"],t["oldest"]=backlog(writes,end)
        t["other"]=sum(w["tick"]==t["tick"] for w in other)
        rows.append(t)
    require(finished==len(writes),"missing callbacks")
    saves=[r for r in rows if r["row"]>=0]
    batches=[]
    for i,t in enumerate(saves):
        ws=[w for w in writes if w["row"]==i]
        first=ws[0]["request"]
        n,age=backlog([w for w in writes if w["row"]<i],first)
        behind,old=backlog(writes,t["save_end"])
        batches.append(dict(fork=f,phase=p,size=size,row=i,tick=t["tick"],first_request=first,
                            request_gap=first-batches[-1]["first_request"] if i else None,
                            tick_gap=t["begin"]-saves[i-1]["begin"] if i else None,
                            prior=n,prior_age=age,pending_save=behind,age_save=old,
                            pending_end=t["pending"],age_end=t["oldest"],wall=t["wall"],save=t["save"],
                            serialize=t["serialize"],metadata=t["metadata"],
                            width=len(ws),zlib=sum(w["zlib"] for w in ws),
                            before=sum(w["file_start"]-w["enter"] for w in ws),
                            region=sum(w["file_stop"]-w["file_start"] for w in ws),
                            after=sum(w["leave"]-w["file_stop"] for w in ws),
                            worker=sum(w["leave"]-w["enter"] for w in ws),
                            last_done=max(w["done"] for w in ws),max_wait=max(w["enter"]-w["request"] for w in ws)))
    delta,age,floor,growth=growing(batches,counts,size)
    start=batches[0]["first_request"]
    last=batches[-1]["first_request"]
    span=last-start
    work=sum(b["worker"] for b in batches[:-1])
    # Only interpret a serial work bound for non-overlapping storage intervals.
    ordered=sorted((r["enter"],r["leave"]) for r in writes)
    overlap=sum(a[1]>b[0] for a,b in zip(ordered,ordered[1:]))
    remaining=sum(max(0,w["leave"]-max(last,w["enter"])) for w in writes if w["row"]<COUNT-1)
    bound=max(0,work-span) if not overlap else None
    require(bound is None or remaining>=bound,"serial bound")
    for b in batches:
        previous=[w for w in writes if w["row"]<b["row"]]
        cut=b["first_request"]
        left,needed=deadline(previous,cut)
        measured=sum(max(0,w["leave"]-max(cut,w["enter"])) for w in previous)
        require(overlap or measured>=left,"suffix bound")
        b["remaining"]=measured
        b["ideal"]=None if overlap else left
        b["required_fraction"]=None if overlap or needed>1 else round(needed,8)
    pairs=batches[2::2]
    require(overlap or batches[-1]["ideal"]>=bound,"suffix vs whole interval")
    require(overlap or all(not b["ideal"] or b["prior"] for b in batches),"work without requests")
    parts={k:sum(b[k] for b in batches) for k in ("zlib","before","region","after","worker")}
    require(parts["worker"]==parts["before"]+parts["region"]+parts["after"],"storage decomposition")
    summary=dict(fork=f,phase=p,size=size,mean_gap=round(span/(COUNT-1),2),
                 min_gap=min(b["request_gap"] for b in batches[1:]),
                 max_gap=max(b["request_gap"] for b in batches[1:]),
                 tick_gap=round((saves[-1]["begin"]-saves[0]["begin"])/(COUNT-1),2),
                 writes=len(writes),other=len(other),**parts,
                 max_prior_age=max(b["prior_age"] for b in batches),
                 max_wait=max(b["max_wait"] for b in batches),
                 pair_crossings=sum(b["prior"]>0 for b in pairs),
                 pair_forced=None if overlap else sum(b["ideal"]>0 for b in pairs),
                 pair_required=max(b["required_fraction"] for b in pairs)
                     if all(b["required_fraction"] is not None for b in pairs) else None,
                 crossings=sum(b["prior"]>0 for b in batches),
                 last_prior=batches[-1]["prior"],peak=max(n for t,n in counts),delta=delta,
                 age_delta=age,late_floor=floor,growing=growth,worker_per_batch=round(work/(COUNT-1),2),
                 overlaps=overlap,work_bound=bound,remaining_work=remaining,
                 end_pending=saves[-1]["pending"],tail=max(0,completed[-1]-saves[-1]["finish"]),
                 last_done=completed[-1],elapsed=completed[-1]-start,
                 **dict(zip(FIELDS,summarize(saves))))
    return rows,batches,summary


def report(folder,out):
    provenance(folder)
    windows,ticks,batches,extras=[],[],[],[]
    records=[]
    ref={}
    for f in range(4):
        path=folder/str(f)
        other=read(path/"other.csv")
        for p in range(6):
            start=260+250*p
            bg=[r for r in other if start<=r["tick"]<start+LENGTH]
            extras.extend([dict(fork=f,phase=p,**r) for r in bg])
            writes=read(path/f"writes{p}.csv")
            rows,series,window=analyze(read(path/f"ticks{p}.csv"),writes,bg,f,p)
            for w in writes:
                key=w["x"],w["z"]
                require(ref.setdefault(key,w["palettes"])==w["palettes"],("palette drift",key))
                records.append(dict(fork=f,phase=p,size=w["size"],row=w["row"],x=w["x"],z=w["z"],
                                    zlib=w["zlib"],before=w["file_start"]-w["enter"],
                                    region=w["file_stop"]-w["file_start"],worker=w["leave"]-w["enter"],
                                    wait=w["enter"]-w["request"],palettes=w["palettes"]))
            ticks.extend(rows)
            batches.extend(series)
            windows.append(window)
        require(len(other)==sum(r["fork"]==f for r in extras),"background outside samples")
    out.mkdir(exist_ok=True,parents=True)
    # Keep same-coordinate comparisons even if a new run has no >50 ms outlier.
    threshold=min(50_000_000,max(r["worker"] for r in records))
    slow={(r["x"],r["z"]) for r in records if r["worker"]>=threshold}
    peers=[r for r in records if (r["x"],r["z"]) in slow]
    for name,items in [("windows",windows),("ticks",ticks),("batches",batches),("peers",peers)]:
        write(out,name+".csv",items[0].keys(),[r.values() for r in items])
    write(out,"other.csv",["fork","phase","tick","triggered","x","z","request","submit","enter","leave","done"],
          [r.values() for r in extras])
    stats=[]
    for size in SIZES:
        partial=[w for w in windows if w["size"]==size]
        print(size,"growing",sum(w["growing"] for w in partial),"last prior",[w["last_prior"] for w in partial])
        for label in ("save","drain"):
            subset=[t for t in ticks if t["size"]==size and (t["row"]>=0)==(label=="save")]
            stats.append([size,label,*summarize(subset)])
    write(out,"summary.csv",["size","scope",*FIELDS],stats)
    data=dict(windows=windows,batches=batches)
    template=Path(__file__).with_name("capacity_view.html").read_text(encoding="utf8")
    (out/"capacity.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                    encoding="utf8",newline="\n")
    print("Checked",len(ticks),"ticks,",len(batches),"batches,",sum(w["writes"] for w in windows),
          "target writes,",len(ref),"coordinates and",len(extras),"additional writes")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.runs,args.output or args.runs.parent)
