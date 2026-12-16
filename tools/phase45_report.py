"""Reconstruct experiment 45 from anonymous events, queue masks and window images."""
import argparse
from collections import Counter, namedtuple
import csv
import json
from pathlib import Path
import zipfile

import observer44_report as prev
import phase45_runs as host
from entities_report import ms
from factor_report import read, require, save
from sync_report import groups

DIMS=("overworld","nether","end")
ATTACH=".neoforge_data_attachments"
REGIONS={"fixture","entities","terrain","poi"}
STAGE="chronon.Stage45"
FORCE="jdk.FileForce"
WRITE="jdk.FileWrite"
WAITS={"jdk.ThreadPark","jdk.JavaMonitorWait","jdk.ThreadSleep","jdk.JavaMonitorEnter"}
WORKER={"atomic","move","temp"}
Event=namedtuple("Event","a b event kind role thread caller")


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    with zipfile.ZipFile(host.SNAP) as z:
        require(meta["seed"]==json.loads(z.read("seed.json")),"snapshot")
    require(meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS and
            tuple(meta["orders"])==host.ORDERS==prev.old.ARMS,"host")
    require([tuple(r) for r in meta["plan"]]==list(host.PLAN) and not meta["aborted"],"incomplete plan")
    keys={f"{k}-{f}" for f,k in host.PLAN}
    require(len(keys)==6 and meta["checked"]=={key:"538" for key in keys},"reloads")
    require(set(meta["files"])=={key+"/"+name for key in keys for name in ["events.csv","ticks.csv","images.gz"]
            +(["detail.csv","system.csv"] if key.startswith("phase-") else [])},"files")
    for name in host.MIXINS+host.EXTRA:
        path="research/deadlines/mixin/"+name+".class"
        require(path in meta["classes"] and (path in meta["control"])==(name in host.MIXINS),"mixins")
    prev.archive.check(root,meta["files"])


def queue(s,nxt,f):
    """Do not infer persistence from a completion. Only earlier async versions can be superseded."""
    missing=s["requested"] & ~s["stored"]
    if not missing:
        prev.check_mask(s,f)
    else:
        require(0<=s["mode"]<3 and 1<=s["row"]<12 and
                s["requested"]==s["done"]==prev.FULL and s["stored"]<prev.FULL,"unconfirmed version")
        require(nxt["tick"]==s["tick"]+1 and nxt["row"]==s["row"]+1 and
                s["last"]>=nxt["edited"] and missing & nxt["overlap"]==missing,"no successor")
        require(s["overlap"]<=prev.FULL and s["hit"] & s["overlap"]==0,"unconfirmed reuse")
        stored=s["stored"]
        slot=1<<((s["row"]-1+7*(f//2))%20)
        changed=(0,slot,prev.FULL)[s["mode"]]
        payload=stored if not s["arm"] else stored & (changed | s["overlap"])
        require(s["payload"]==payload and s["hit"]==stored^payload,"payload")
        require(s["header"] & ~stored==0 and payload & s["header"]==payload
                and (s["arm"]==2 or s["header"]==stored),"header")
        s.update(data=payload.bit_count(),heads=s["header"].bit_count(),after=max(0,s["last"]-s["end"]))
        require(6*s["data"]<=s["bytes"]-8192*s["heads"]<=4096*s["data"],"bytes")
    s["merged"]=missing.bit_count()


def clock(folder,f,observer):
    ticks=read(folder/"ticks.csv")
    prev.old.clock(f,ticks)
    history=read(prev.PARENT/f"runs/{f}/writes.csv")
    offset=0
    for i,s in enumerate(ticks):
        queue(s,ticks[i+1] if i+1<len(ticks) else None,f)
        s["observer"]=observer
        if s["requests"]:
            order=prev.unpack(s["low"],s["high"])
            require(sorted(order)==list(range(20)) and order==[e["slot"] for e in history[offset:offset+20]],
                    "submission order")
            offset+=20
    require(offset==len(history)==4800,"coverage")
    return ticks


def table(path):
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def span(row):
    a=int(row["start"])
    b=a+int(row["duration"])
    require(0<a<=b,"interval")
    return a,b


def event(row):
    return Event(*span(row),row["event"],row["kind"],row["role"],int(row["thread"]),row["caller"])


def intersects(x,y):
    return x[0]<y[1] and y[0]<x[1]


def overlap(left,right):
    return prev.union_ns((max(a[0],b[0]),min(a[1],b[1])) for a in left for b in right if intersects(a,b))


def within(child,parent):
    return parent[0]<=child[0]<=child[1]<=parent[1]


def select(events,spans):
    """Sweep time-ordered, non-overlapping intervals. Keep events crossing either edge."""
    index=0
    events=sorted(events)
    end=0
    for a,b in spans:
        require(end<=a<=b,"overlapping windows")
        end=b
        while index<len(events) and events[index].b<=a:
            index+=1
        block=[]
        i=index
        while i<len(events) and events[i].a<b:
            if events[i].b>a:
                block.append(events[i])
            i+=1
        yield block


def io_windows(records,spans,ticks):
    files=[r for r in records if r["target"]=="fixture" and r["event"]==WRITE]
    for j in range(18):
        first=100+25*j
        block=[r for r in ticks if first<=r["tick"]<=first+24]
        limits=spans[first][0],spans[first+24][1]
        writes=[r for r in files if intersects(span(r),limits)]
        require(all(within(span(r),limits) for r in writes) and
                len(writes)==sum(r["data"]+r["heads"] for r in block) and
                sum(int(r["bytes"]) for r in writes)==sum(r["bytes"] for r in block),"window IO")


def validate_detail(records,events):
    expected=Counter((r["event"],*span(r),r["target"]) for r in records if r["event"] in (FORCE,WRITE))
    actual=Counter((e.event,e.a,e.b,e.kind if e.kind in REGIONS|{"level"} else "other")
                   for e in events if e.event in (FORCE,WRITE))
    require(actual==expected,"IO coverage")
    sizes={}
    for r in records:
        if r["event"]==WRITE and r["target"]=="other":
            sizes.setdefault(span(r),[]).append(int(r["bytes"]))
    atoms=sorted(e for e in events if e.event==STAGE and e.kind=="atomic")
    calls=Counter()
    jobs=[]
    for e in events:
        require(e.event in {FORCE,WRITE,STAGE}|WAITS,"event type")
        if e.event==FORCE and e.kind in REGIONS:
            require(e.caller=="RegionFile" and e.role=="io","region stack")
        if e.event==STAGE:
            require(e.role==("io" if e.kind in WORKER else "server"),"stage thread")
        if e.event in WAITS:
            require(e.role=="server","wait thread")
    extra=[e for e in events if e.event==FORCE and e.kind not in REGIONS]
    parts=[e for e in events if e.event==STAGE and e.kind in {"temp","move"}]+extra
    require(len(parts)==3*len(atoms) and len(extra)==len(atoms),"force count")
    parts.extend(e for e in events if e.event==WRITE and e.kind.endswith(ATTACH))
    for job,section in zip(atoms,select(parts,[(e.a,e.b) for e in atoms])):
        require(len(section)>=3 and all(within(e,job) and e.thread==job.thread for e in section),"atomic nesting")
        temp,*writes,force,move=section
        require(temp.kind=="temp" and temp.b<=force.a<=force.b<=move.a and move.kind=="move" and
                force.event==FORCE and force.role=="io" and force.caller=="SavedData.atomicWrite","atomic stack")
        calls[force.kind]+=1
        if force.kind.endswith(ATTACH):
            require(writes and all(e.event==WRITE and e.kind==force.kind and temp.b<=e.a<=e.b<=force.a and
                    len(sizes[e[:2]])==1 for e in writes),"ambiguous attachment bytes")
            jobs.append((job,temp,force,move,sum(sizes[e[:2]][0] for e in writes)))
        else:
            require(not writes,"unmatched attachment writes")
    require(sum(e.event==STAGE and e.kind=="save" for e in events)==242,"save count")
    for dim in DIMS:
        require(calls[dim+ATTACH]==242,"missing attachment")
    require(set(calls)<=set(d+ATTACH for d in DIMS)|{"overworld.raids","nether.raids","end.raids_end"},
            "unexpected saved data")
    return calls,jobs


def attachments(events,jobs,spans,ticks,f,observer):
    """One LevelAttachmentsSavedData per dimension save. Check FIFO independently of tick containment."""
    dimensions=sorted(e for e in events if e.event==STAGE and e.kind in DIMS)
    data=sorted(e for e in events if e.event==STAGE and e.kind=="data")
    joins=sorted(e for e in events if e.event==STAGE and e.kind=="join")
    inputs=[(40,True),(68,True)]+[(s["tick"],bool(s["forces"])) for s in ticks if s["requests"]]
    require(len(jobs)==len(dimensions)==len(data)==3*len(inputs),"attachment coverage")
    results=[]
    index=0
    for i,(dim,submit,(job,temp,force,move,size)) in enumerate(zip(dimensions,data,jobs)):
        tick,sync=inputs[i//3]
        require(within(submit,dim) and force.kind==dim.kind+ATTACH and submit.a<=job.a,"attachment order")
        if sync:
            require(index<len(joins) and within(joins[index],dim) and job.b<=joins[index].b,"missing barrier")
            index+=1
        if tick<70:
            continue
        require(within(dim,spans[tick]),"dimension order")
        results.append(dict(observer=observer,fork=f,tick=tick,dim=dim.kind,sync=int(sync),written_B=size,
                start_delay_ms=ms(max(0,job.a-submit.b)),temp_ms=ms(temp.b-temp.a),force_ms=ms(force.b-force.a),
                move_ms=ms(move.b-move.a),atomic_ms=ms(job.b-job.a),late_ms=ms(max(0,job.b-spans[tick][1]))))
    require(index==len(joins),"extra joins")
    return results

def main_spans(s,bounds,local):
    """Validate nesting before partitioning the main thread into disjoint intervals."""
    stages=[e for e in local if e.event==STAGE and e.role=="server"]
    require(all(within(e,bounds) for e in stages),"cross-tick stage")
    if not s["requests"]:
        require(not stages,"unexpected save")
        return {}
    expected=Counter(dict(save=1,tag=1,levelFile=1,compress=1,replace=1,entities=3,chunks=3,data=3,
                          join=3*s["forces"],**dict.fromkeys(DIMS,1)))
    require(Counter(e.kind for e in stages)==expected,"stage count")
    spans={k:[e for e in stages if e.kind==k] for k in expected}
    dims=sorted(spans[d][0] for d in DIMS)
    def nested(parent,children):
        require(all(within(x,parent) for x in children) and
                all(x.b<=y.a for x,y in zip(children,children[1:])),"stage nesting")
    nested(spans["save"][0],dims+spans["tag"])
    nested(spans["tag"][0],spans["levelFile"])
    nested(spans["levelFile"][0],spans["compress"]+spans["replace"])
    for i,dim in enumerate(dims):
        nested(dim,[spans[k][i] for k in ("data","chunks","entities")]+spans["join"][i:i+1])
    return spans


def partition(s,base,bounds,local):
    phases=main_spans(s,bounds,local)
    files=[e for e in local if e.event in (FORCE,WRITE,"jdk.GCPhasePause")]
    waits=[e for e in local if e.event in WAITS]
    attachment=[e for e in local if e.event==FORCE and e.kind.endswith(ATTACH)]
    join=phases.get("join",[])
    def dur(name):
        return sum(e.b-e.a for e in phases.get(name,[]))
    def residual(name):
        return dur(name)-overlap(phases.get(name,[]),files)
    time=bounds[1]-bounds[0]
    uncovered=time-overlap([bounds],files)
    require(ms(uncovered)==base["remaining_ms"],"JFR union")
    # Parent minus direct children. Empty nodes make the no-save case identical.
    children={"tick":["save"],"save":[*DIMS,"tag"],"tag":["levelFile"],"levelFile":["compress","replace"]}
    amounts={"tick":time,"dim":sum(dur(k) for k in DIMS)}
    missing={"tick":uncovered,"dim":sum(residual(k) for k in DIMS)}
    children["dim"]=["data","chunks","entities","join"]
    keys=("tick","save","dim","data","chunks","entities","join","tag","levelFile","compress","replace")
    for k in keys:
        amounts[k]=amounts.get(k,dur(k))-sum(dur(x) for x in children.get(k,[]))
        missing[k]=missing.get(k,residual(k))-sum(residual(x) for x in children.get(k,[]))
    require(sum(amounts.values())==time and sum(missing.values())==uncovered and
            all(0<=missing[k]<=amounts[k] for k in keys),"stage accounting")
    return dict(**base,
                attach_n=len(attachment),attach_ms=ms(overlap([bounds],attachment)),
                join_force_ms=ms(overlap(join,attachment)),join_wait_ms=ms(overlap(join,waits)),
                server_wait_ms=ms(overlap([bounds],waits)),level_file_ms=ms(dur("levelFile")),
                **{d+"_ms":ms(dur(d)) for d in DIMS},
                **{k+"_only_ms":ms(v) for k,v in amounts.items()},
                **{k+"_gap_ms":ms(v) for k,v in missing.items()})


def timeline(row,bounds,events):
    """Relative microseconds only for display. CSV accounting retains nanoseconds."""
    lanes=[]
    for e in events:
        if e.event==STAGE:
            key=e.kind
        elif e.event in WAITS:
            key="wait"
        elif e.event==FORCE and e.kind.endswith(ATTACH):
            key="force"
        elif e.event==WRITE and e.kind=="level":
            key="levelWrite"
        elif e.kind=="fixture":
            key="fixture"
        else:
            key="other"
        a=max(bounds[0],e.a)-bounds[0]
        b=min(bounds[1],e.b)-bounds[0]
        lanes.append([key,round(a/1000,1),round(b/1000,1)])
    fields=("observer","fork","tick","mode","arm","part","span_ms","remaining_ms","attach_ms",
            "join_only_ms","join_force_ms","level_file_ms","replace_only_ms","replace_gap_ms")
    return dict(**{k:row[k] for k in fields},lanes=lanes)


def analyze(folder,observer,f,charts=None):
    ticks=clock(folder,f,observer)
    images=prev.images(folder,f,observer,ticks)
    base=prev.recording(folder,f,ticks)
    records=table(folder/"events.csv")
    spans={int(r["tick"]):span(r) for r in records if r["event"]=="chronon.Tick43"}
    io_windows(records,spans,ticks)
    for s,r in zip(ticks,base):
        r["observer"]=observer
        r["merged"]=s["merged"]
        r["qout"]=s["qout"]
        r["cpu_ms"]=ms(s["cpu"])
    if observer=="jfr":
        return ticks,images,base,[],[],[]
    detail=[event(r) for r in table(folder/"detail.csv")]
    counts,jobs=validate_detail(records,detail)
    tasks=attachments(detail,jobs,spans,ticks,f,observer)
    forces=[dict(observer=observer,fork=f,target=k,n=v) for k,v in sorted(counts.items())]
    detail.extend(Event(*span(r),r["event"],"-","-",0,"-") for r in records if r["event"]=="jdk.GCPhasePause")
    limits=[spans[s["tick"]] for s in ticks]
    phases=[]
    for s,r,b,events in zip(ticks,base,limits,select(detail,limits)):
        row=partition(s,r,b,events)
        phases.append(row)
        if charts is not None and s["requests"] and s["tick"]>=100:
            charts.append(timeline(row,b,events))
    return ticks,images,base,phases,forces,tasks


def costs(windows):
    pairs=[]
    for (f,m,a),batch in groups(windows,["fork","mode","arm"]):
        require(len(batch)==2 and batch[0]["start"]==batch[1]["start"],"paired windows")
        old,new=({r["observer"]:r for r in batch}[k] for k in ("jfr","phase"))
        pairs.append(dict(fork=f,mode=m,arm=a,start=old["start"],jfr_ms=old["mean_ms"],phase_ms=new["mean_ms"],
                          **{k:prev.delta(new,old,k) for k in
                             ("mean_ms","p50_ms","p95_ms","window_ms","cpu_ms","alloc_B")}))
    return pairs


def report(exp,out):
    root=exp/"runs"
    provenance(root)
    prev.old.provenance(prev.PARENT/"runs")
    ticks,images,events,phases,counts,tasks=[],[],[],[],[],[]
    charts=[]
    for f,obs in host.PLAN:
        rows=analyze(root/f"{obs}-{f}",obs,f,charts)
        for output,block in zip((ticks,images,events,phases,counts,tasks),rows):
            output.extend(block)
    ws=prev.windows(ticks)
    require(len(ws)==108,"window count")
    summary=[dict(observer=k,mode=m,arm=a,part=p,**prev.metrics(block),merged=sum(s["merged"] for s in block))
             for (k,m,a,p),block in groups(ticks,["observer","mode","arm","part"])]
    data=dict(summary=summary,windows=ws,costs=costs(ws),images=images,events=events,phases=phases,forces=counts,
              attachments=tasks)
    pilot=exp/"pilot"
    if pilot.exists():
        manifest=json.loads((pilot/"manifest.json").read_text())
        require(manifest["checked"]=={"phase-2":"538"} and manifest["aborted"]=={"jfr-2":11},"pilot record")
        prev.archive.check(pilot,manifest["files"])
        _,pics,_,stages,calls,jobs=analyze(pilot/"phase-2","pilot",2,charts)
        data.update(pilot_images=pics,pilot_phases=stages,pilot_forces=calls,pilot_attachments=jobs)
    out.mkdir(exist_ok=True,parents=True)
    for name,block in data.items():
        save(out,name,block)
    page=Path(__file__).with_name("phase45_view.html").read_text(encoding="utf8")
    (out/"timeline.html").write_text(page.replace("__DATA__",json.dumps(charts,separators=(",",":"))),
                                     encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
