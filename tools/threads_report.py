"""Experiment 23. Validate three-way host runs, service costs and paired differences."""
import argparse
import json
import zipfile
import math
from pathlib import Path
import re
from statistics import fmean,median

from deadline_report import require, write
from queue_report import read,check_io,backlog,timeline,summarize,FIELDS,EXTRA
from capacity_report import targets,growing,LENGTH,COUNT
import threads_runs as q

SIZES=(40,-24)
FORKS=6
LIMIT=48
COMPARISONS=((0,1),(0,2),(1,2))
STAGES=("to_mailbox","offer","to_storage","before","region","after","callback")
# Independent table for the Java rotation, including workload reversal on odd forks.
MODES=((0,2,1,0,2,1),(0,1,2,0,1,2),(1,0,2,1,0,2),
       (1,2,0,1,2,0),(2,1,0,2,1,0),(2,0,1,2,0,1))


def plan(f,p):
    return SIZES[(f+p)%2],MODES[f][p]


def read_cost(path):
    # Unlike the NBT fingerprint column in writes*.csv, full is a count here.
    return [{k:int(v) for k,v in row.items()} for row in read(path)]


def provenance(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    seed=meta["seed"]
    require(meta["sources"]==q.sources() and meta["flags"]==q.lab.FLAGS and seed["properties"]==q.t.PROPS
            and seed["java"]==json.loads(q.t.PREV.read_text())["java"],"source or runtime drift")
    require(all(meta["sources"][name]==value for name,value in seed["sources"].items()),"generator drift")
    require(meta["classes"]["research/deadlines/Barrels.class"]==seed["classes"]["research/deadlines/Barrels.class"],
            "fixture changed")
    with zipfile.ZipFile(q.SNAP) as z:
        require(json.loads(z.read("seed.json"))==seed,"fixture changed")
    names=["prep.csv","contracts.txt","other.csv",*(f"{prefix}{j}.csv" for prefix in ("ticks","writes") for j in range(6))]
    require(meta["files"]=={f"{f}/{s}":q.lab.digest(folder/str(f)/s) for f in range(FORKS) for s in names},"files")
    require(len(meta["checked"])==FORKS,"reload count")
    for f,token in enumerate(meta["checked"]):
        game,fork=map(int,token.split(","))
        require(fork==f and game>1510 and game==int(meta["checked"][0].split(",")[0]),"checkpoint")
    return meta


def guards(rows):
    require(len(rows)==9,"guard count")
    for mode in range(3):
        cases=rows[3*mode:3*mode+3]
        for index,rec in enumerate(cases):
            require((rec["phase"],rec["threads"],rec["size"])==
                    (-1-3*mode-index,mode,(0,2,2048)[index]),"guard order")
            require(0<=rec["high"]<=LIMIT,"guard slot count")
        contract,drift,overwrite=cases
        if mode==0:
            require(not any(v for r in cases for k,v in r.items() if k not in ("phase","size")),"disabled guards")
            continue
        require(contract["high"]==LIMIT and
                all(contract[k]>0 for k in ("full","invalid","rejected","oversized","merged","used")),"coverage")
        require(drift["offered"]==2 and drift["invalid"]==drift["rejected"]==1 and drift["used"]==0,"fallback cases")
        require(overwrite["offered"]==overwrite["high"]==overwrite["invalid"]==1 and
                overwrite["merged"]==2047 and overwrite["used"]==0,"first only")


def validate_slots(prep,n,packed):
    require(all(v>=0 for k,v in prep.items() if k!="size"),prep)
    require(prep["high"]<=LIMIT and prep["used"]+prep["full"]+prep["oversized"]+
            prep["invalid"]+prep["rejected"]==prep["offered"]==(n if prep["threads"] else 0),prep)
    require(prep["merged"]==0 and prep["packed"]<=packed,prep)
    if prep["threads"]:
        require(prep["threads"] in (1,2) and prep["high"]>0,"mode or slots")
    if prep["used"]==n:
        require(prep["packed"]==packed,"compressed lengths")
    if not prep["threads"]:
        require(not any(v for k,v in prep.items() if k not in ("phase","size")),prep)


def validate(ticks,writes,other,f,p,size=None):
    if size is None:
        size,_=plan(f,p)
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
            require(w["request"]<=w["offer_begin"]<=w["offer_end"]<=w["enter"],"mailbox trace")
            require(all(w[k]>=0 for k in ("offer_cpu","offer_alloc","write_cpu","write_alloc")),"counter drift")
            last=w["submit"]


def overlap(t,writes):
    # Region writes are serial and can belong to earlier batches. Only the duration of
    # writeCompressed is known. Inclusion-exclusion gives a conservative overlap bound.
    spans=[max(0,min(t["finish"],w["file_stop"])-max(t["begin"],w["file_start"])) for w in writes]
    total=sum(spans)
    require(total<=t["wall"],"overlapping region writes")
    return dict(region_overlap=total,longest_overlap=max(spans,default=0),
                overlap_floor=max(0,total+t["compress"]-t["wall"]))


def analyze(ticks,writes,other,f,p,prep):
    size,on=plan(f,p)
    return analyze_window(ticks,writes,other,f,p,prep,layout=f,size=size,threads=on)


def analyze_window(ticks,writes,other,f,p,prep,*,layout,size,threads):
    """Shared storage timeline. Callers supply the independently expected workload."""
    validate(ticks,writes,other,layout,p,size)
    require((prep["phase"],prep["size"],prep["threads"])==(p,size,threads),"wrong path")
    require(all(a["offer_end"]<=b["offer_begin"] for a,b in zip(writes,writes[1:])),"mailbox order")
    require(all(a["leave"]<=b["enter"] for a,b in zip(writes,writes[1:])),"storage order")
    validate_slots(prep,len(writes),sum(w["zlib"] for w in writes))
    counts=timeline(writes)
    rows=[]
    finished=0
    completed=sorted(w["done"] for w in writes)
    for tick in ticks:
        t=tick.copy()
        t["fork"]=f
        t["threads"]=threads
        t["wall"]=t["finish"]-t["begin"]
        t["save"]=t["save_end"]-t["save_start"]
        end=t["finish"]
        next_done=sum(d<=end for d in completed)
        t["completed_since_previous"]=next_done-finished
        finished=next_done
        t["pending"],t["oldest"]=backlog(writes,end)
        t["other"]=sum(w["tick"]==t["tick"] for w in other)
        t.update(overlap(t,writes))
        rows.append(t)
    require(finished==len(writes),"missing callbacks")
    saves=[r for r in rows if r["row"]>=0]
    batches=[]
    for i,t in enumerate(saves):
        ws=[w for w in writes if w["row"]==i]
        first=ws[0]["request"]
        n,age=backlog([w for w in writes if w["row"]<i],first)
        behind,old=backlog(writes,t["save_end"])
        batches.append(dict(fork=f,threads=threads,phase=p,size=size,row=i,tick=t["tick"],first_request=first,
                            request_gap=first-batches[-1]["first_request"] if i else None,
                            tick_gap=t["begin"]-saves[i-1]["begin"] if i else None,
                            prior=n,prior_age=age,pending_save=behind,age_save=old,
                            pending_end=t["pending"],age_end=t["oldest"],wall=t["wall"],save=t["save"],
                            serialize=t["serialize"],metadata=t["metadata"],
                            width=len(ws),zlib=sum(w["zlib"] for w in ws),
                            mailbox_cpu=sum(w["offer_cpu"]+w["write_cpu"] for w in ws),
                            mailbox_alloc=sum(w["offer_alloc"]+w["write_alloc"] for w in ws),
                            to_mailbox=sum(w["offer_begin"]-w["request"] for w in ws),
                            offer=sum(w["offer_end"]-w["offer_begin"] for w in ws),
                            to_storage=sum(w["enter"]-w["offer_end"] for w in ws),
                            before=sum(w["file_start"]-w["enter"] for w in ws),
                            region=sum(w["file_stop"]-w["file_start"] for w in ws),
                            after=sum(w["leave"]-w["file_stop"] for w in ws),
                            callback=sum(w["done"]-w["leave"] for w in ws),
                            worker=sum(w["leave"]-w["enter"] for w in ws),
                            last_done=max(w["done"] for w in ws),max_wait=max(w["enter"]-w["request"] for w in ws)))
    delta,age,floor,growth=growing(batches,counts,size)
    latencies=[w["done"]-w["request"] for w in writes]
    require(sum(latencies)==sum(b[k] for b in batches for k in STAGES),"request decomposition")
    costs={("prep_"+k):v for k,v in prep.items() if k not in ("phase","threads","size")}
    first=batches[0]["first_request"]
    end=saves[-1]["finish"]
    last=completed[-1]
    summary=dict(fork=f,phase=p,size=size,threads=threads,
                 writes=len(writes),other=len(other),
                 over50=sum(t["wall"]>50_000_000 for t in saves),
                 region_max=max(w["file_stop"]-w["file_start"] for w in writes),
                 gap=round((batches[-1]["first_request"]-first)/11,2),
                 crossings=sum(b["prior"]>0 for b in batches),last_prior=batches[-1]["prior"],
                 delta=delta,age_delta=age,late_floor=floor,growing=growth,
                 peak=max(n for t,n in counts),max_age=max(b["prior_age"] for b in batches),
                 elapsed=max(end,last)-saves[0]["begin"],tail=max(0,last-end),end_pending=saves[-1]["pending"],
                 latency=round(fmean(latencies),2),latency95=sorted(latencies)[math.ceil(.95*len(writes))-1],
                 inversions=sum(a["done"]>b["done"] for a,b in zip(writes,writes[1:])),
                 **{k:sum(b[k] for b in batches) for k in ("worker","zlib","region","metadata","serialize",
                                                           "offer","mailbox_cpu","mailbox_alloc")},
                 **{k:sum(t[k] for t in saves) for k in ("gc_ms","waited_ms","blocked_ms","replace","compress",
                                                         "region_overlap","overlap_floor")},
                 **costs,**dict(zip(FIELDS,summarize(saves))))
    return rows,batches,summary


def measure(folder,f):
    path=folder/str(f)
    other=read(path/"other.csv")
    prep=read_cost(path/"prep.csv")
    require(len(prep)==15,"setup and measured windows")
    guards(prep[:9])
    require("reopen OK" in (path/"contracts.txt").read_text(),"contracts")
    count=0
    seen={}
    for p in range(6):
        start=260+250*p
        bg=[w for w in other if start<=w["tick"]<start+LENGTH]
        count+=len(bg)
        writes=read(path/f"writes{p}.csv")
        t,b,s=analyze(read(path/f"ticks{p}.csv"),writes,bg,f,p,prep[p+9])
        order=[(w["row"],w["x"],w["z"],w["palettes"]) for w in writes]
        require(seen.setdefault(s["size"],order)==order,"order or palette drift")
        yield t,b,s,[dict(fork=f,phase=p,**w) for w in bg]
    require(count==len(other),"background outside windows")


METRICS=("mean","p95","p99","elapsed","tail","latency","peak","crossings","serialize","metadata",
         "zlib","gap","cpu","alloc","mailbox_cpu","mailbox_alloc","prep_cpu","prep_alloc","prep_wait","region")


def compare(windows):
    result=[]
    for size in SIZES:
        for f in range(FORKS):
            group=sorted((s for s in windows if s["fork"]==f and s["size"]==size),key=lambda s:s["threads"])
            require([r["threads"] for r in group]==[0,1,2],"incomplete triple")
            for before,after in COMPARISONS:
                a,b=group[before],group[after]
                diff={k:round(a[k]-b[k],2) for k in METRICS}
                result.append(dict(size=size,fork=f,before=before,after=after,phase_a=a["phase"],phase_b=b["phase"],**diff))
    return result


def sensitivity(pairs):
    stats=[]
    for size in SIZES:
        for a,b in COMPARISONS:
            group=[p for p in pairs if (p["size"],p["before"],p["after"])==(size,a,b)]
            require(sorted(p["fork"] for p in group)==list(range(FORKS)),"pair count")
            for k in ("elapsed","mean","p95","tail","latency","crossings","serialize","metadata","prep_wait"):
                v=[p[k] for p in group]
                loo=[fmean(v[:i]+v[i+1:]) for i in range(len(v))]
                stats.append(dict(size=size,before=a,after=b,metric=k,wins=sum(x>0 for x in v),
                                  median=median(v),mean=round(fmean(v),2),
                                  min_drop_one=round(min(loo),2),max_drop_one=round(max(loo),2)))
    return stats


def stages(batches):
    """Per-request elapsed time, partitioned by batch width. Parallel work can overlap it."""
    rows=[]
    for size in SIZES:
        for n in range(3):
            for width in ((40,) if size==40 else (40,8)):
                group=[b for b in batches if (b["size"],b["threads"],b["width"])==(size,n,width)]
                count=sum(b["width"] for b in group)
                require(len(group)==FORKS*(COUNT if size>0 else COUNT//2),"batch count")
                values={k:sum(b[k] for b in group) for k in STAGES}
                rows.append(dict(size=size,threads=n,width=width,batches=len(group),requests=count,
                                 tick_mean=round(fmean(b["wall"] for b in group),2),
                                 with_prior=sum(b["prior"]>0 for b in group),
                                 prior_mean=round(fmean(b["prior"] for b in group),2),
                                 latency=round(sum(values.values())/count,2),
                                 **{k:round(v/count,2) for k,v in values.items()}))
    return rows


def report(folder,out):
    provenance(folder)
    out.mkdir(parents=True,exist_ok=True)
    windows,batches,ticks,other=[],[],[],[]
    for f in range(FORKS):
        for t,b,s,bg in measure(folder,f):
            windows.append(s)
            ticks.extend(t)
            batches.extend(b)
            other.extend(bg)
    pairs=compare(windows)
    stats=[]
    for size in SIZES:
        for on in range(3):
            sub=[s for s in windows if s["size"]==size and s["threads"]==on]
            for scope in ("save","drain"):
                ts=[t for t in ticks if t["size"]==size and t["threads"]==on and (t["row"]>=0)==(scope=="save")]
                row=dict(size=size,threads=on,scope=scope,**dict(zip(FIELDS,summarize(ts))))
                if scope=="save":
                    row.update({k:round(fmean(s[k] for s in sub),2) for k in
                                ("tail","elapsed","latency","gap","zlib","prep_cpu","prep_alloc","mailbox_cpu","mailbox_alloc",
                                 "prep_wait","prep_snapshot","prep_validate","prep_encode","prep_queue","region")})
                    row.update(crossings=sum(s["crossings"] for s in sub),peak=max(s["peak"] for s in sub),
                               growing=sum(s["growing"] for s in sub))
                stats.append(row)
    spikes=sorted((t for t in ticks if t["wall"]>50_000_000),key=lambda t:-t["wall"])
    fields=("fork","phase","size","threads","tick","row","wall","cpu","save","serialize","metadata","compress",
            "replace","gc_ms","waited_ms","blocked_ms","pending","region_overlap","longest_overlap","overlap_floor")
    write(out,"spikes.csv",fields,[[t[k] for k in fields] for t in spikes])
    for name,items in [("windows",windows),("ticks",ticks),("batches",batches),("pairs",pairs),
                       ("sensitivity",sensitivity(pairs)),("stages",stages(batches)),("summary",stats)]:
        fields=items[0].keys()
        write(out,name+".csv",fields,[[r.get(k) for k in fields] for r in items])
    write(out,"other.csv",["fork","phase","tick","triggered","x","z","request","submit","enter","leave","done"],
          [r.values() for r in other])
    data=dict(windows=windows,batches=batches)
    template=Path(__file__).with_name("threads_view.html").read_text(encoding="utf8")
    (out/"threads.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                   encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(batches),"batches,",sum(s["writes"] for s in windows),
          "writes and",len(other),"other submissions")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
