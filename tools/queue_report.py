"""Offline analysis of experiment 19. All times are nanoseconds unless labelled otherwise."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import fmean, median
import zipfile

from deadline_report import require, write
import queue_runs as q

RATES=(10,20,40,0)
N=512
DEPTH=32
SLOTS=16
LENGTH=96
FIELDS=("samples","mean","p50","p95","p99","max","over50_fraction","cpu","alloc","heap_max")
EXTRA=("levels","maps","serialize","metadata","file","compress","replace","players")


def read(path):
    with path.open(newline="") as f:
        return [{k:v if k in ("full","palettes") else int(v) for k,v in r.items()} for r in csv.DictReader(f)]


def provenance(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    seed=meta["seed"]
    require(meta["sources"]==q.sources() and meta["flags"]==q.lab.FLAGS and seed["properties"]==q.t.PROPS
            and seed["java"]==json.loads(q.t.PREV.read_text())["java"],"source or runtime drift")
    require(all(meta["sources"][name]==value for name,value in seed["sources"].items()),"generator drift")
    require(meta["classes"]["research/deadlines/Barrels.class"]==seed["classes"]["research/deadlines/Barrels.class"],
            "fixture class changed")
    archive=folder.parent/"snapshot.zip"
    if archive.exists():
        with zipfile.ZipFile(archive) as z:
            require(json.loads(z.read("seed.json"))==seed,"snapshot")
            require(sorted(z.namelist())==sorted(["seed.json",*("world/"+k for k in seed["world"])]),"snapshot entries")
            for name,digest in seed["world"].items():
                require(hashlib.sha256(z.read("world/"+name)).hexdigest()==digest,name)
    names=["other.csv",*(f"{prefix}{j}.csv" for prefix in ("ticks","writes") for j in range(4))]
    require(meta["files"]=={f"{f}/{s}":q.lab.digest(folder/str(f)/s) for f in range(4) for s in names},"files")
    require(len(meta["checked"])==4,"reloads")
    for f,token in enumerate(meta["checked"]):
        game,step=map(int,token.split(","))
        require(step==1+(3+f)%4 and game>1080,"checkpoint")
    return meta


def check_io(w):
    require(0<w["request"]<=w["submit"]<=w["done"] and
            w["request"]<=w["enter"]<=w["leave"]<=w["done"],w)


def validate(ticks,writes,other,f,p):
    rate=RATES[(f+p)%4]
    gap=2 if rate==10 else 1
    require((len(ticks),len(writes))==(LENGTH,N),"sample count")
    stop=0
    for i,t in enumerate(ticks):
        row=i//gap if i%gap==0 and i//gap<SLOTS else -1
        require((t["phase"],t["rate"],t["tick"],t["offset"],t["row"])==
                (p,rate,300+p*260+i,i,row),t)
        require(stop<=t["begin"]<t["finish"] and all(v>=0 for k,v in t.items() if k!="row"),t)
        stop=t["finish"]
        n=0 if row<0 else DEPTH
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
        group=writes[row*DEPTH:(row+1)*DEPTH]
        require({w["x"] for w in group}==set(range(192,224)),"missing or duplicate chunk")
        last=t["save_start"]
        for w in group:
            check_io(w)
            require((w["phase"],w["rate"],w["row"],w["z"])==(p,rate,row,200+row) and
                    last<=w["request"]<=w["submit"]<=t["save_end"] and w["done"]<=ticks[-1]["finish"],w)
            require(all(re.fullmatch("[0-9a-f]{64}",w[k]) for k in ("palettes","full")),w)
            last=w["submit"]


def backlog(writes,t):
    active=[w for w in writes if w["request"]<=t<w["done"]]
    return len(active),t-min((w["request"] for w in active),default=t)


def timeline(writes):
    events=sorted([(w["request"],1) for w in writes]+[(w["done"],-1) for w in writes])
    pending=0
    counts=[]
    for when,change in events:
        pending+=change
        counts.append((when,pending))
    require(pending==0,"unbalanced callbacks")
    return counts


def summarize(ticks):
    times=sorted(r["wall"] for r in ticks)
    n=len(times)
    return [n,round(fmean(times),2),*(times[math.ceil(n*q/100)-1] for q in (50,95,99,100)),
            round(sum(t>50_000_000 for t in times)/n,7),
            *(round(fmean(r[k] for r in ticks),2) for k in ("cpu","alloc")),max(r["heap"] for r in ticks)]


def growing(batches,counts):
    first=batches[:4]
    last=batches[-4:]
    delta=median(r["prior"] for r in last)-median(r["prior"] for r in first)
    age=median(r["prior_age"] for r in last)-median(r["prior_age"] for r in first)
    lo,hi=batches[8]["first_request"],batches[15]["first_request"]
    floor=min(n for t,n in counts if lo<=t<hi)
    return delta,age,floor,int(floor>0 and delta>=DEPTH and age>0)


def analyze(ticks,writes,other,f,p):
    validate(ticks,writes,other,f,p)
    rate=RATES[(f+p)%4]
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
    require(finished==N,"missing callbacks")
    saves=[r for r in rows if r["row"]>=0]
    batches=[]
    for i,t in enumerate(saves):
        ws=writes[i*DEPTH:(i+1)*DEPTH]
        first=ws[0]["request"]
        n,age=backlog(writes[:i*DEPTH],first)
        behind,old=backlog(writes,t["save_end"])
        batches.append(dict(fork=f,phase=p,rate=rate,row=i,tick=t["tick"],first_request=first,
                            prior=n,prior_age=age,pending_save=behind,age_save=old,
                            pending_end=t["pending"],age_end=t["oldest"],wall=t["wall"],save=t["save"],
                            serialize=t["serialize"],metadata=t["metadata"],
                            worker=sum(w["leave"]-w["enter"] for w in ws),
                            last_done=max(w["done"] for w in ws),max_wait=max(w["enter"]-w["request"] for w in ws)))
    delta,age,floor,growth=growing(batches,counts)
    start=batches[0]["first_request"]
    last=batches[-1]["first_request"]
    span=last-start
    work=sum(b["worker"] for b in batches[:-1])
    # Only interpret a serial work bound for non-overlapping storage intervals.
    ordered=sorted((r["enter"],r["leave"]) for r in writes)
    overlap=sum(a[1]>b[0] for a,b in zip(ordered,ordered[1:]))
    remaining=sum(max(0,w["leave"]-max(last,w["enter"])) for w in writes[:-DEPTH])
    bound=max(0,work-span) if not overlap else None
    require(bound is None or remaining>=bound,"serial bound")
    summary=dict(fork=f,phase=p,rate=rate,mean_gap=round(span/15,2),
                 tick_gap=round((saves[-1]["begin"]-saves[0]["begin"])/15,2),
                 other=len(other),crossings=sum(b["prior"]>0 for b in batches),
                 last_prior=batches[-1]["prior"],peak=max(n for t,n in counts),delta=delta,
                 age_delta=age,late_floor=floor,growing=growth,worker_per_batch=round(work/15,2),
                 overlaps=overlap,work_bound=bound,remaining_work=remaining,
                 end_pending=saves[-1]["pending"],tail=max(0,completed[-1]-saves[-1]["finish"]),
                 last_done=completed[-1],elapsed=completed[-1]-start,
                 **dict(zip(FIELDS,summarize(saves))))
    return rows,batches,summary


def report(folder,out):
    provenance(folder)
    windows,ticks,batches,extras=[],[],[],[]
    ref=None
    for f in range(4):
        path=folder/str(f)
        other=read(path/"other.csv")
        for p in range(4):
            start=300+260*p
            bg=[r for r in other if start<=r["tick"]<start+LENGTH]
            extras.extend([dict(fork=f,phase=p,**r) for r in bg])
            writes=read(path/f"writes{p}.csv")
            rows,series,window=analyze(read(path/f"ticks{p}.csv"),writes,bg,f,p)
            coords=[(w["x"],w["z"]) for w in writes]
            hashes={(w["x"],w["z"]):w["palettes"] for w in writes}
            if ref is None:
                ref=(coords,hashes)
            window["different_order"]=sum(a!=b for a,b in zip(coords,ref[0]))
            window["different_palettes"]=sum(v!=ref[1][k] for k,v in hashes.items())
            ticks.extend(rows)
            batches.extend(series)
            windows.append(window)
        require(len(other)==sum(r["fork"]==f for r in extras),"background outside samples")
    out.mkdir(exist_ok=True,parents=True)
    for name,items in [("windows",windows),("ticks",ticks),("batches",batches)]:
        write(out,name+".csv",items[0].keys(),[r.values() for r in items])
    write(out,"other.csv",["fork","phase","tick","triggered","x","z","request","submit","enter","leave","done"],
          [r.values() for r in extras])
    stats=[]
    for rate in RATES:
        partial=[r for r in windows if r["rate"]==rate]
        print(rate,"growing",sum(r["growing"] for r in partial),"last prior",[r["last_prior"] for r in partial])
        for label in ("save","stream","drain"):
            stop=30 if rate==10 else 15
            subset=[t for t in ticks if t["rate"]==rate and
                    ((label=="save" and t["row"]>=0) or (label=="stream" and t["offset"]<=stop)
                     or (label=="drain" and t["offset"]>stop))]
            stats.append([rate,label,*summarize(subset)])
    write(out,"summary.csv",["rate","scope",*FIELDS],stats)
    data=dict(windows=windows,batches=batches)
    template=Path(__file__).with_name("queue_view.html").read_text(encoding="utf8")
    (out/"queue.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                 encoding="utf8",newline="\n")
    print("Checked 4 boots, 1536 ticks, 256 batches, 8192 target writes and",len(extras),"additional submissions")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.runs,args.output or args.runs.parent)
