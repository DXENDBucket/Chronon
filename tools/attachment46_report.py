"""Verify the atomic-write witnesses, submitted versions, JFR bytes and reloads for experiment 46."""
import argparse
import base64
import gzip
import json
from math import ceil
from pathlib import Path
from statistics import fmean
import zipfile

import attachment46_runs as host
import phase45_report as phase
from entity_nbt import compound
from factor_report import require, save
from phase45_report import prev, table, span
from sync_report import groups

NAMES=("overworld","nether","end")
STEPS=(40,68,70,71,72,73,74,75,*(100+25*j+r for j in range(18) for r in range(13)))
VERSION=(3,(3955).to_bytes(4,"big"))
FIELD=b"chronon_deadline_lab:count"


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    with zipfile.ZipFile(host.SNAP) as z:
        require(meta["seed"]==json.loads(z.read("seed.json")),"world")
        require((root/"guard/a.gz").read_bytes()==z.read("world/data/neoforge_data_attachments.dat"),"seed bytes")
    require(meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS and
            tuple(meta["orders"])==host.ORDERS==prev.old.ARMS,"host")
    require([tuple(r) for r in meta["plan"]]==list(host.PLAN) and not meta["aborted"],"incomplete runs")
    keys={f"{k}-{f}" for f,k in host.PLAN}
    require(len(keys)==6 and meta["checked"]=={key:"538" for key in keys},"reloads")
    expected={key+"/"+name for key in keys for name in ["events.csv","ticks.csv","images.gz",
              "level0.dat","level1.dat","level2.dat"]+(["attachments.csv"] if key.startswith("capture-") else [])}
    require(set(meta["files"])==expected|{"guard/a.gz","guard/b.gz","guard/cases.csv"},"files")
    require(all("research/deadlines/mixin/"+m+".class" in meta["classes"] for m in host.MIXINS+host.EXTRA),
            "mixins")
    prev.archive.check(root,meta["files"])


def witnesses(guard):
    a,b=((guard/name).read_bytes() for name in ("a.gz","b.gz"))
    require(len(a)==len(b)==48 and compound(gzip.decompress(a))=={b"data":(10,{}),b"DataVersion":VERSION}
            and gzip.decompress(b)==gzip.decompress(a)[:-2]+b"r\x00","same length data")
    cases=table(guard/"cases.csv")
    by={(r["scenario"],r["path"]):r for r in cases}
    require(len(by)==len(cases)==10,"case count")
    for name,initial in (("unchanged","A"),("deleted","missing"),("external","B"),("readonly","A"),("inflight","A")):
        original,skip=by[name,"host"],by[name,"skip"]
        require(all(s["before"]==initial and s["no_cleanup"]=="0" for s in (original,skip)),"guard setup")
        require(original["after"]=="A" and original["order"]=={"inflight":"ABA","readonly":"AE"}.get(name,"AA")
                and original["error"]==("AccessDeniedException" if name=="readonly" else "none")
                and original["same_file"]==("true" if name=="readonly" else "false"),"host outcome")
        require(skip["after"]==("B" if name=="inflight" else initial) and skip["error"]=="none"
                and skip["order"]==("ABS" if name=="inflight" else "AS")
                and skip["same_file"]==("false" if name in ("deleted","inflight") else "true"),"skip outcome")
    return cases

def decode_frame(frame,dim,tick):
    row=0 if tick<100 else (tick-100)%25
    value=(11+(row//3)%2,17,-1)[dim]
    tag={} if dim==2 else {FIELD:(3,value.to_bytes(4,"big"))}
    require(compound(gzip.decompress(frame))=={b"data":(10,tag),b"DataVersion":VERSION},"attachment NBT")
    return value


def journal(events,ticks):
    """Match writes to the following force in serial execution order, including work spanning ticks."""
    spans={int(r["tick"]):span(r) for r in events if r["event"]=="chronon.Tick43"}
    by_tick={s["tick"]:s for s in ticks}
    phase.io_windows(events,spans,ticks)
    jobs=[]
    size=start=end=0
    current=None
    for r in sorted((r for r in events if r["target"].startswith("attach")),key=span):
        dim=int(r["target"].removeprefix("attach"))
        begin,stop=span(r)
        require(end<=begin<=stop and dim in range(3),"worker order")
        end=stop
        if r["event"]==phase.WRITE:
            if not size:
                current=dim
                start=begin
            require(current==dim and int(r["bytes"])>0,"write group")
            size+=int(r["bytes"])
        else:
            require(r["event"]==phase.FORCE and current==dim and size>0 and int(r["bytes"])==0,"force group")
            jobs.append(dict(dim=dim,size=size,start=start,end=stop,force_ns=stop-begin))
            size=0
            current=None
    require(not size and len(jobs)==len(STEPS)*3,"force coverage")
    for i,t in enumerate(STEPS):
        block=jobs[3*i:3*i+3]
        require(sorted(e["dim"] for e in block)==[0,1,2],"dimension coverage")
        for e in block:
            e["tick"]=t
            if t>=70:
                bounds=spans[t]
                require(e["start"]>=bounds[0] and (not by_tick[t]["forces"] or e["end"]<=bounds[1]),
                        "force outside barrier")
    return jobs


def decode_trace(raw,ticks,jobs,f):
    require(len(raw)==len(jobs)==len(STEPS)*3,"trace coverage")
    by_tick={s["tick"]:s for s in ticks}
    last={}
    results=[]
    end=submitted=0
    for i,(r,job) in enumerate(zip(raw,jobs)):
        x={k:int(v) for k,v in r.items() if k!="encoded"}
        t,d=x["tick"],x["dim"]
        require(x["id"]==i and (t,d)==(job["tick"],job["dim"]),"submit order")
        frame=base64.b64decode(r["encoded"],validate=True)
        require(len(frame)==x["size"]==job["size"],"JFR length")
        require(decode_frame(frame,d,t)==x["value"],"input")
        require(submitted<=x["submitted"]<=x["started"]<=x["returned"] and end<=x["started"],"worker FIFO")
        submitted=x["submitted"]
        end=x["returned"]
        require(0<=x["copy_ns"] and 0<=x["compare_ns"] and x["alloc_B"]>=0 and
                x["copy_ns"]+x["compare_ns"]<=end-x["started"],"timer")
        prior,data=last.get(d,(None,None))
        require(x["prev"]==(-1 if prior is None else prior["id"]),"previous id")
        require(x["same"]==int(frame==data),"byte comparison")
        require(x["pending"] in (0,1) and (not x["pending"] or prior and prior["returned"]>=submitted),
                "inflight flag")
        last[d]=(x,frame)
        if t<70:
            continue
        s=by_tick[t]
        require(s["edited"]<=submitted<=s["saved"] and (not s["forces"] or end<=s["saved"]),"save boundary")
        results.append(dict(fork=f,id=i,tick=t,part=s["part"],mode=s["mode"],arm=s["arm"],row=s["row"],
                sync=s["forces"],dim=NAMES[d],value=x["value"],size=len(frame),same=x["same"],
                same_size=int(len(frame)==len(data)),pending=x["pending"],
                wait_ns=x["started"]-submitted,worker_ns=end-x["started"],force_ns=job["force_ns"],
                after_ns=max(0,end-s["end"]),copy_ns=x["copy_ns"],compare_ns=x["compare_ns"],alloc_B=x["alloc_B"]))
    return results,[last[d][1] for d in range(3)]


TAIL_FIELDS=("observer","fork","tick","mode","arm","part","wall_ms","cpu_ms","qout","merged",
             "save_ms","wait1_ms","span_ms","fixture_write_ms","fixture_force_ms","attach_force_ms",
             "level_write_ms","gc_ms","union_ms","remaining_ms")


def slow_ticks(records,ticks,f,observer):
    """Clip all recorded calls to the same JFR clock. Categories can overlap."""
    spans={int(r["tick"]):span(r) for r in records if r["event"]=="chronon.Tick43"}
    files=[phase.Event(*span(r),r["event"],r["target"],"",0,"")
           for r in records if r["event"]!="chronon.Tick43"]
    require(all(e.event in (phase.WRITE,phase.FORCE,"jdk.GCPhasePause") for e in files),"JFR kind")
    slow=[s for s in ticks if s["end"]-s["begin"]>50_000_000]
    intervals=[spans[s["tick"]] for s in slow]
    for s,bounds,block in zip(slow,intervals,phase.select(files,intervals)):
        def duration(event,target=""):
            return phase.ms(phase.overlap([bounds],[e for e in block
                             if e.event==event and e.kind.startswith(target)]))
        covered=phase.overlap([bounds],block)
        total=bounds[1]-bounds[0]
        yield dict(observer=observer,fork=f,tick=s["tick"],mode=s["mode"],arm=s["arm"],part=s["part"],
                   wall_ms=phase.ms(s["end"]-s["begin"]),cpu_ms=phase.ms(s["cpu"]),qout=s["qout"],merged=s["merged"],
                   save_ms=phase.ms(s["saved"]-s["edited"]) if s["requests"] else 0,
                   wait1_ms=phase.ms(s["wait1"]),span_ms=phase.ms(total),
                   fixture_write_ms=duration(phase.WRITE,"fixture"),fixture_force_ms=duration(phase.FORCE,"fixture"),
                   attach_force_ms=duration(phase.FORCE,"attach"),level_write_ms=duration(phase.WRITE,"level"),
                   gc_ms=duration("jdk.GCPhasePause"),union_ms=phase.ms(covered),remaining_ms=phase.ms(total-covered))


def analyze(folder,f,observer):
    ticks=phase.clock(folder,f,observer)
    photos=prev.images(folder,f,observer,ticks)
    require(len(list(prev.old.file_events(folder/"events.csv",ticks)))==132,"entity barriers")
    records=table(folder/"events.csv")
    jobs=journal(records,ticks)
    checkpoint=[(folder/f"level{d}.dat").read_bytes() for d in range(3)]
    for d,frame in enumerate(checkpoint):
        decode_frame(frame,d,STEPS[-1])
    results=[]
    if observer=="capture":
        results,last=decode_trace(table(folder/"attachments.csv"),ticks,jobs,f)
        require(last==checkpoint,"last publication")
    return ticks,photos,results,jobs,checkpoint,list(slow_ticks(records,ticks,f,observer))


def aggregate(key,block):
    f,sync,d=key
    def stats(name):
        vals=sorted(r[name] for r in block)
        return {name+"_mean":round(fmean(vals),3),name+"_p50":vals[ceil(len(vals)*.50)-1],
                name+"_p95":vals[ceil(len(vals)*.95)-1],name+"_p99":vals[ceil(len(vals)*.99)-1]}
    return dict(fork=f,sync=sync,dim=d,n=len(block),equal=sum(r["same"] for r in block),
                length_false=sum(r["same_size"] and not r["same"] for r in block),
                pending=sum(r["pending"] for r in block),late=sum(r["after_ns"]>0 for r in block),
                max_after_ns=max(r["after_ns"] for r in block),
                **{k:v for name in ("size","compare_ns","copy_ns","alloc_B","wait_ns","worker_ns","force_ns")
                   for k,v in stats(name).items()})


def compare(windows):
    rows=[]
    for (f,m,a),pair in groups(windows,["fork","mode","arm"]):
        require(len(pair)==2 and pair[0]["start"]==pair[1]["start"],"matched windows")
        c,b=({r["observer"]:r for r in pair}[k] for k in ("capture","control"))
        rows.append(dict(fork=f,mode=m,arm=a,start=c["start"],control_ms=b["mean_ms"],capture_ms=c["mean_ms"],
                         **{k:prev.delta(c,b,k) for k in ("mean_ms","p50_ms","p95_ms","p99_ms",
                                                        "window_ms","alloc_B","cpu_ms")}))
    require(len(rows)==54,"window count")
    return rows

def report(exp,out):
    root=exp/"runs"
    provenance(root)
    prev.old.provenance(prev.PARENT/"runs")
    cases=witnesses(root/"guard")
    ticks,images,trace,checks,tails=[],[],[],[],[]
    reference={}
    for f,k in host.PLAN:
        batch,photos,versions,jobs,checkpoint,late=analyze(root/f"{k}-{f}",f,k)
        tails.extend(late)
        signature=sorted((r["tick"],r["dim"],r["size"]) for r in jobs)
        require(reference.setdefault(f,(signature,checkpoint))==(signature,checkpoint),"paired files")
        checks.append(dict(fork=f,observer=k,saves=len(STEPS),forces=len(jobs),
                           attachment_B=sum(r["size"] for r in jobs),entity_requests=sum(s["requests"] for s in batch),
                           entity_done=sum(s["done"].bit_count() for s in batch),
                           entity_merged=sum(s["merged"] for s in batch),peak_qout=max(s["qout"] for s in batch),
                           max_force_ns=max(r["force_ns"] for r in jobs)))
        ticks.extend(batch)
        trace.extend(versions)
        images.extend(photos)
    windows=prev.windows(ticks)
    pairs=compare(windows)
    summary=[dict(observer=k,mode=m,arm=a,part=p,**prev.metrics(block),merged=sum(s["merged"] for s in block))
             for (k,m,a,p),block in groups(ticks,["observer","mode","arm","part"])]
    formal=[s for s in ticks if s["part"]=="active" and s["mode"]>=0]
    runs=[dict(observer=k,fork=f,**prev.metrics(block)) for (k,f),block in groups(formal,["observer","fork"])]
    totals=[]
    for k in ("control","capture"):
        for sync in (0,1,"all"):
            block=[s for s in formal if s["observer"]==k and (sync=="all" or s["forces"]==sync)]
            require(len(block)==(648 if sync=="all" else 324),"formal ticks")
            totals.append(dict(observer=k,sync=sync,**prev.metrics(block),merged=sum(s["merged"] for s in block)))
    active=[r for r in trace if r["part"]=="active"]
    costs=[aggregate(key,block) for key,block in groups(active,["fork","sync","dim"])]
    require(len(costs)==18 and all(r["n"]==108 for r in costs),"active coverage")
    overall=aggregate(("all","all","all"),active)
    out.mkdir(parents=True,exist_ok=True)
    for name,batch in dict(checks=checks,trace=trace,images=images,windows=windows,pairs=pairs,
                           summary=summary,runs=runs,totals=totals,costs=costs,overall=[overall]).items():
        save(out,name,batch)
    save(out,"tails",tails,TAIL_FIELDS)
    page=Path(__file__).with_name("attachment46_view.html").read_text(encoding="utf8")
    payload=json.dumps(dict(cases=cases,trace=active),separators=(",",":")).replace("<","\\u003c")
    (out/"attachments.html").write_text(page.replace("__DATA__",payload),encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
