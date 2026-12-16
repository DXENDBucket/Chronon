"""Experiment 22. End-to-end paired saves on the host and precompression costs."""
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
import mailbox_runs as q
import overwrite_runs as extra

SIZES=(32,40,-24)
ORDER=(32,40,-24,-24,40,32)
LIMIT=48


def plan(f,p):
    return ORDER[(p+f)%6],(p+f//2)%2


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
    require(meta["files"]=={f"{f}/{s}":q.lab.digest(folder/str(f)/s) for f in range(4) for s in names},"files")
    require(len(meta["checked"])==4,"reload count")
    for f,token in enumerate(meta["checked"]):
        game,fork=map(int,token.split(","))
        require(fork==f and game>1510,"checkpoint")
    return meta


def validate_overwrite(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    require(meta["sources"]==extra.sources() and meta["flags"]==q.lab.FLAGS and
            meta["java"]==json.loads(q.t.PREV.read_text())["java"],"overwrite source drift")
    require(meta["files"]=={f"{i}.csv":q.lab.digest(folder/f"{i}.csv") for i in range(3)},"overwrite files")
    for mode in range(3):
        checks=read_cost(folder/f"{mode}.csv")
        require(len(checks)==2+int(mode==2),"overwrite runs")
        if mode==2:
            require(checks[0]["phase"]==-2 and checks[0]["used"]>0,"contract retest")
        a,b=checks[-2:]
        require(a["invalid"]==a["rejected"]==int(mode!=0) and a["used"]==0,"fallback cases")
        require(b["size"]==2048 and b["high"]<=LIMIT,"overwrite pressure")
        if mode==2:
            require(b["offered"]==b["high"]==b["invalid"]==1 and b["merged"]==2047 and b["used"]==0,
                    "first only")
        if mode==1:
            require(b["offered"]==2048,"overwrite total")


def validate_slots(prep,n,packed):
    require(all(v>=0 for k,v in prep.items() if k!="size"),prep)
    require(prep["high"]<=LIMIT and prep["used"]+prep["full"]+prep["oversized"]+
            prep["invalid"]+prep["rejected"]==prep["offered"]==prep["enabled"]*n,prep)
    require(prep["merged"]==0 and prep["packed"]<=packed,prep)
    if prep["used"]==n:
        require(prep["packed"]==packed,"compressed lengths")
    if not prep["enabled"]:
        require(not any(v for k,v in prep.items() if k not in ("phase","size")),prep)


def validate(ticks,writes,other,f,p):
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
            last=w["submit"]


def analyze(ticks,writes,other,f,p,prep):
    validate(ticks,writes,other,f,p)
    size,on=plan(f,p)
    require((prep["phase"],prep["size"],prep["enabled"])==(p,size,on),"wrong path")
    require(all(a["leave"]<=b["enter"] for a,b in zip(writes,writes[1:])),"storage order")
    validate_slots(prep,len(writes),sum(w["zlib"] for w in writes))
    counts=timeline(writes)
    rows=[]
    finished=0
    completed=sorted(w["done"] for w in writes)
    for tick in ticks:
        t=tick.copy()
        t["fork"]=f
        t["enabled"]=on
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
        batches.append(dict(fork=f,enabled=on,phase=p,size=size,row=i,tick=t["tick"],first_request=first,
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
    latencies=[w["done"]-w["request"] for w in writes]
    costs={("prep_"+k):v for k,v in prep.items() if k not in ("phase","enabled","size")}
    first=batches[0]["first_request"]
    end=saves[-1]["finish"]
    last=completed[-1]
    summary=dict(fork=f,phase=p,size=size,enabled=on,
                 writes=len(writes),other=len(other),
                 gap=round((batches[-1]["first_request"]-first)/11,2),
                 crossings=sum(b["prior"]>0 for b in batches),last_prior=batches[-1]["prior"],
                 delta=delta,age_delta=age,late_floor=floor,growing=growth,
                 peak=max(n for t,n in counts),max_age=max(b["prior_age"] for b in batches),
                 elapsed=max(end,last)-saves[0]["begin"],tail=max(0,last-end),end_pending=saves[-1]["pending"],
                 latency=round(fmean(latencies),2),latency95=sorted(latencies)[math.ceil(.95*len(writes))-1],
                 inversions=sum(a["done"]>b["done"] for a,b in zip(writes,writes[1:])),
                 **{k:sum(b[k] for b in batches) for k in ("worker","zlib","region","metadata","serialize")},
                 **costs,**dict(zip(FIELDS,summarize(saves))))
    return rows,batches,summary


def measure(folder,f):
    path=folder/str(f)
    other=read(path/"other.csv")
    prep=read_cost(path/"prep.csv")
    require(len(prep)==8 and (prep[0]["phase"],prep[1]["phase"])==(-1,-2),"missing self-test")
    require(prep[0]["offered"]==0 and prep[1]["high"]==LIMIT and
            all(prep[1][k]>0 for k in ("full","invalid","rejected","oversized","merged","used")),"coverage")
    require("reopen OK" in (path/"contracts.txt").read_text(),"contracts")
    count=0
    seen={}
    for p in range(6):
        start=260+250*p
        bg=[w for w in other if start<=w["tick"]<start+LENGTH]
        count+=len(bg)
        writes=read(path/f"writes{p}.csv")
        t,b,s=analyze(read(path/f"ticks{p}.csv"),writes,bg,f,p,prep[p+2])
        order=[(w["row"],w["x"],w["z"],w["palettes"]) for w in writes]
        require(seen.setdefault(s["size"],order)==order,"order or palette drift")
        yield t,b,s,[dict(fork=f,phase=p,**w) for w in bg]
    require(count==len(other),"background outside windows")


def compare(windows):
    result=[]
    for size in SIZES:
        for f in range(4):
            group=[s for s in windows if s["fork"]==f and s["size"]==size]
            off,on=sorted(group,key=lambda s:s["enabled"])
            require((off["enabled"],on["enabled"])==(0,1),"unpaired")
            diff={k:round(off[k]-on[k],2) for k in ("mean","p95","p99","elapsed","tail","latency","peak",
                                                   "crossings","serialize","metadata","zlib","gap","cpu","alloc")}
            result.append(dict(size=size,fork=f,off_phase=off["phase"],on_phase=on["phase"],**diff))
    return result


def sensitivity(pairs):
    stats=[]
    for size in SIZES:
        group=[p for p in pairs if p["size"]==size]
        require(sorted(p["fork"] for p in group)==list(range(4)),"pair count")
        for k in ("elapsed","mean","p95","tail","latency","crossings"):
            v=[p[k] for p in group]
            loo=[fmean(v[:i]+v[i+1:]) for i in range(len(v))]
            stats.append(dict(size=size,metric=k,wins=sum(x>0 for x in v),
                              median=median(v),mean=round(fmean(v),2),
                              min_drop_one=round(min(loo),2),max_drop_one=round(max(loo),2)))
    return stats



def report(folder,guards,out):
    provenance(folder)
    validate_overwrite(guards)
    out.mkdir(parents=True,exist_ok=True)
    windows,batches,ticks,other=[],[],[],[]
    for f in range(4):
        for t,b,s,bg in measure(folder,f):
            windows.append(s)
            ticks.extend(t)
            batches.extend(b)
            other.extend(bg)
    pairs=compare(windows)
    stats=[]
    for size in SIZES:
        group=[p for p in pairs if p["size"]==size]
        print(size,"faster tick/elapsed/tail",*[sum(p[k]>0 for p in group) for k in ("mean","elapsed","tail")])
        for on in (0,1):
            sub=[s for s in windows if s["size"]==size and s["enabled"]==on]
            for scope in ("save","drain"):
                ts=[t for t in ticks if t["size"]==size and t["enabled"]==on and (t["row"]>=0)==(scope=="save")]
                row=dict(size=size,enabled=on,scope=scope,**dict(zip(FIELDS,summarize(ts))))
                if scope=="save":
                    row.update({k:round(fmean(s[k] for s in sub),2) for k in
                                ("tail","elapsed","latency","gap","zlib","prep_cpu","prep_alloc")})
                    row.update(crossings=sum(s["crossings"] for s in sub),peak=max(s["peak"] for s in sub),
                               growing=sum(s["growing"] for s in sub))
                stats.append(row)
    for name,items in [("windows",windows),("ticks",ticks),("batches",batches),("pairs",pairs),
                       ("sensitivity",sensitivity(pairs)),("summary",stats)]:
        fields=items[0].keys()
        write(out,name+".csv",fields,[[r.get(k) for k in fields] for r in items])
    write(out,"other.csv",["fork","phase","tick","triggered","x","z","request","submit","enter","leave","done"],
          [r.values() for r in other])
    data=dict(windows=windows,batches=batches,pairs=pairs)
    template=Path(__file__).with_name("mailbox_view.html").read_text(encoding="utf8")
    (out/"mailbox.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                   encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(batches),"batches,",sum(s["writes"] for s in windows),
          "writes and",len(other),"other submissions")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--guards",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.guards or args.runs.parent/"guards",args.output or args.runs.parent)
