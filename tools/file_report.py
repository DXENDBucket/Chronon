"""Reconcile experiment 26's JFR events with host intervals and matched control JVMs."""
import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
import zipfile

import factor_report as prev
import factor_runs as original
import file_runs as q
from deadline_report import require
from factor_report import read, save

ORDERS=("3021","0132","2310","1203")
OBS=(1,0,0,1,1,0,0,1)
WRITE="jdk.FileWrite"
LIMIT=50_000_000


def plan(i,p):
    path=int(ORDERS[i//2][p])
    return 0,path&1,path&2


def provenance(root,runner=q,extra=("events.csv","stages.csv")):
    meta=json.loads((root/"manifest.json").read_text())
    require(tuple(meta["trace"])==OBS==runner.TRACE,"observation schedule")
    return verify_archive(root,runner,meta,[extra if observed else () for observed in OBS])


def verify_archive(root,runner,meta,extras):
    require(len(extras)==8 and tuple(meta["forks"])==runner.FORKS==(6,6,0,0,4,4,2,2),"schedule")
    require(meta["sources"]==runner.sources() and meta["flags"]==q.lab.FLAGS,"source or runtime drift")
    seed=meta["seed"]
    require(seed["properties"]==q.t.PROPS and seed["java"]==json.loads(q.t.PREV.read_text())["java"],"runtime")
    require(all(meta["sources"][k]==v for k,v in seed["sources"].items()),"generator drift")
    with zipfile.ZipFile(q.SNAP) as z:
        require(json.loads(z.read("seed.json"))==seed,"fixture changed")
    control,detail=meta["classes"]
    fixture="research/deadlines/Barrels.class"
    require(control[fixture]==seed["classes"][fixture] and control.items()<=detail.items(),"changed control")
    require(meta["checked"]==[f"1022,{f}" for f in q.FORKS],"restart")
    names=["prep.csv","contracts.txt","preflight.csv","other.csv",
           *(f"{k}{p}.csv" for p in range(4) for k in ("ticks","writes"))]
    files={f"{i}/{n}" for i,more in enumerate(extras) for n in names+list(more)}
    require(set(meta["files"])==files and all(q.lab.digest(root/k)==v for k,v in meta["files"].items()),"raw files")
    for i in range(8):
        q.check_inputs(root,i)
    # Compare with the precise stalled baseline of experiment 25, not its timing.
    old=original.HERE/"runs"
    old_files=json.loads((old/"manifest.json").read_text())["files"]
    for p in range(4):
        name=f"6/writes{p}.csv"
        require(q.lab.digest(old/name)==old_files[name],"reference file drift")
        fields=("row","x","z","full","palettes","zlib")
        prior=read(old/name)
        replay=read(root/"0"/f"writes{p}.csv")
        require(len(prior)==len(replay)==480 and all(a[k]==b[k] for a,b in zip(prior,replay) for k in fields),
                "different from experiment 25 stalled input")
    prev.balance(tuple(o for o in ORDERS for _ in range(2)))
    return meta


def measure(root,i,obs=OBS):
    for ts,bs,w,bg,skips in prev.common.measure(root,i,plan):
        ws=read(root/str(i)/f'writes{w["phase"]}.csv')
        prev.check_mailbox(ws,skips)
        for row in [w,*ts,*bs,*bg]:
            row.update(pair=i//2,trace=obs[i],path=w["threads"]+w["reuse"])
        w["serial"]=w["offer"]+w["worker"]
        for b in bs:
            batch=[x for x in ws if x["row"]==b["row"]]
            fallback=[x for x in batch if x["slot_full"]]
            b["slot_full"]=len(fallback)
            b["fallback_before"]=sum(x["file_start"]-x["enter"] for x in fallback)
            b["fallback_region"]=sum(x["file_stop"]-x["file_start"] for x in fallback)
            b["serial"]=b["worker"]+b["offer"]
        require(sum(b["slot_full"] for b in bs)==w["prep_full"],"fallback count")
        yield ts,bs,w,bg,ws


def covered(a,b,intervals):
    """Length of a union clipped to [a,b). Overlapping intervals count once."""
    last=a
    total=0
    for x,y in sorted(intervals):
        require(x<=y,"negative interval")
        if x>=b or last>=b:
            break
        if y>last:
            total+=min(y,b)-max(last,x)
            last=y
    return total


def span(e):
    return (e["begin"],e["end"])


def calibrate(anchors):
    # e.begin() happens between two nanoTime calls. Work in integer ns even for epoch values.
    require(anchors and all(e["hi"]>=e["value"] for e in anchors),"clock bracket")
    low=max(e["start"]-e["hi"] for e in anchors)
    high=min(e["start"]-e["value"] for e in anchors)
    require(low<=high and high-low<=10_000,"inconsistent or imprecise JFR clock")
    return low,high


def pauses(events,a,b):
    pending={}
    safe=[]
    gc=[]
    for e in events:
        k=e["value"]
        if e["event"]=="jdk.SafepointBegin":
            require(k not in pending,"duplicate safepoint")
            pending[k]=e["begin"]
        elif e["event"]=="jdk.SafepointEnd":
            if k not in pending:
                require(e["end"]<a,"missing safepoint start")
            else:
                safe.append((pending.pop(k),e["end"]))
        elif e["event"]=="jdk.GCPhasePause":
            gc.append(span(e))
    # Stopping a JFR recording can leave the final Begin without its End.
    require(all(x>b for x in pending.values()),"unterminated safepoint in measurement")
    return safe,gc


def recording(folder,i,first,last):
    stages=read(folder/"stages.csv")
    require(len(stages)==48 and len({s["thread"] for s in stages})==1,"stage count or main thread")
    main=stages[0]["thread"]
    with (folder/"events.csv").open() as f:
        events=[{k:v if k in ("event","target") else int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    events.sort(key=lambda e:e["start"])
    clocks=[e for e in events if e["event"]=="chronon.Clock"]
    require(len(clocks)==107 and all(e["thread"]==main for e in clocks),"clock count")
    low,high=calibrate(clocks)
    shift=(low+high)//2
    for e in events:
        require(e["duration"]>=0 and e["event"] in ("jdk.SafepointBegin","jdk.SafepointEnd",
                "jdk.GCPhasePause","chronon.Clock",WRITE,"jdk.FileForce"),"invalid event")
        e["begin"]=e["start"]-shift
        e["end"]=e["begin"]+e["duration"]
    tests=[e for e in events if e["target"]=="test"]
    require([(e["event"],e["value"],e["thread"]) for e in tests]==
            [(WRITE,26,main),("jdk.FileForce",0,main)]*2 and
            tests[1]["end"]<first<last<tests[2]["begin"],"missing file controls")
    safe,gc=pauses(events,first,last)
    record=dict(fork=i,clocks=len(clocks),shift=shift,shift_low=low,shift_high=high,width=high-low,
                control_writes=2,control_forces=2,safepoints=len(safe),gc_pauses=len(gc))
    return stages,events,safe,gc,record


def target_files(ws,region):
    # Region files in different directories can share a basename. Do not use that as identity.
    pending={}
    pairs=[]
    for e in region:
        k=e["thread"]
        if k in pending:
            data=pending.pop(k)
            require(e["value"]==8192 and data["end"]<=e["begin"],"expected region header")
            pairs.append((data,e))
        else:
            pending[k]=e
    require(not pending,"missing region header")
    by_size={}
    for a,b in pairs:
        by_size.setdefault(a["value"],[]).append((a,b))
    matches=[]
    for w in ws:
        candidates=[(a,b) for a,b in by_size.get(w["zlib"]+5,[])
                    if w["file_start"]<=a["begin"] and b["end"]<=w["file_stop"]]
        require(len(candidates)==1,"absent or ambiguous region write")
        matches.append(candidates[0])
    used={id(a) for a,b in matches}
    require(len(used)==len(ws),"reused event")
    return matches,[(a,b) for a,b in pairs if id(a) not in used]


PARTS=("create","opening","write1","write2","replace")
EXTRA=("file_work","remainder","compress_rest","gc_tick","safe_tick","safe_meta","safe_outside",
       "old_io","new_io","other_io","io_overlap","write_overlap")


def decompose(t,s,level,io,other,safe,gc):
    a,b=s["metadata_start"],s["metadata_stop"]
    require(t["tick"]==s["tick"] and b-a==t["metadata"] and
            t["save_start"]<=a<=s["create_start"]<=s["create_stop"]<=t["level_start"]<=
            s["open_start"]<=s["open_stop"]<=t["level_stop"]<=s["replace_start"]<=s["replace_stop"]<=b<=t["save_end"]
            and t["replace"]==s["replace_stop"]-s["replace_start"],"metadata order")
    require(len(level)==2 and level[0]["value"]==10 and level[1]["value"]>0 and
            all(e["thread"]==s["thread"] for e in level) and
            s["open_stop"]<=level[0]["begin"]<=level[0]["end"]<=level[1]["begin"]<=level[1]["end"]<=t["level_stop"],
            "level event coverage")
    work=[(s["create_start"],s["create_stop"]),(s["open_start"],s["open_stop"]),
          *map(span,level),(s["replace_start"],s["replace_stop"])]
    old=[v for row,v in io if row<t["row"]]
    new=[v for row,v in io if row==t["row"]]
    main_io=old+new
    require(not any(row>t["row"] and span_[0]<b for row,span_ in io),"future region write")
    sectors=main_io+other
    active=covered(a,b,work)
    pause=covered(a,b,safe+gc+work)-active
    parts={name:y-x for name,(x,y) in zip(PARTS,work)}
    rest=t["compress"]-parts["opening"]-parts["write1"]-parts["write2"]
    require(rest>=0 and active==sum(parts.values()) and active+pause<=b-a,"interval accounting")
    return dict(**{k:t[k] for k in ("fork","pair","phase","path","row","tick","wall","cpu","serialize",
                                   "metadata","compress","level_cpu","level_overlap","gc_ms","pending")},
                **parts,file_work=active,remainder=b-a-active,compress_rest=rest,bytes1=level[0]["value"],
                bytes2=level[1]["value"],gc_tick=covered(t["begin"],t["finish"],gc),
                safe_tick=covered(t["begin"],t["finish"],safe),safe_meta=covered(a,b,safe),
                safe_outside=pause,unclassified=b-a-active-pause,old_io=covered(a,b,old),new_io=covered(a,b,new),
                other_io=covered(a,b,other),io_overlap=covered(a,b,sectors),
                write_overlap=sum(covered(*span(e),sectors) for e in level),
                **{k+"_offset":x-a for k,(x,y) in zip(PARTS,work)})


def inspect(root,i,windows):
    first=windows[0][0][0]["begin"]
    last=windows[-1][0][-1]["finish"]
    stages,events,safe,gc,rec=recording(root/str(i),i,first,last)
    details=[]
    for ts,bs,w,_,ws in windows:
        p=w["phase"]
        files=[e for e in events if e["event"] in (WRITE,"jdk.FileForce")
               and ts[0]["begin"]<=e["begin"]<ts[-1]["finish"]]
        require(all(e["end"]<=ts[-1]["finish"] for e in files),"unfinished event")
        levels=[e for e in files if e["event"]==WRITE and e["target"]=="level"]
        region=[e for e in files if e["event"]==WRITE and e["target"]=="region"]
        require(len(levels)==24,"level coverage")
        targets,other=target_files(ws,region)
        io=[(r["row"],span(e)) for r,pair in zip(ws,targets) for e in pair]
        extra=[span(e) for pair in other for e in pair]
        for j,t in enumerate(ts[:12]):
            d=decompose(t,stages[p*12+j],levels[2*j:2*j+2],io,extra,safe,gc)
            d["prior"]=bs[j]["prior"]
            d["slot_full"]=bs[j]["slot_full"]
            details.append(d)
        for k,v in dict(level_writes=len(levels),target_writes=len(io),other_writes=len(extra),
                        level_forces=sum(e["target"]=="level" and e["event"]=="jdk.FileForce" for e in files),
                        region_forces=sum(e["target"]=="region" and e["event"]=="jdk.FileForce" for e in files),
                        region_data_bytes=sum(a["value"] for a,b in targets),
                        region_header_bytes=sum(b["value"] for a,b in targets),
                        region_data_time=sum(a["duration"] for a,b in targets),
                        region_header_time=sum(b["duration"] for a,b in targets),
                        other_max_bytes=max((a["value"] for a,b in other),default=0)).items():
            rec[k]=max(rec.get(k,0),v) if k=="other_max_bytes" else rec.get(k,0)+v
    return details,rec


def costs(windows):
    """Each group has exactly one window per included path, all with the same batch count."""
    per_tick=("serialize","metadata","compress","replace","serial","region")
    fields=("mean","cpu","alloc","elapsed","tail","latency")
    return {**{k:round(fmean(w[k] for w in windows),3) for k in fields},
            **{k:round(fmean(w[k] for w in windows)/12,3) for k in per_tick},
            **{k:sum(w[k] for w in windows) for k in ("over50","crossings","growing","prep_full")}}


def compare(windows):
    require(len(windows)==32,"window count")
    result=[]
    for i in range(4):
        for path in (-1,0,1,2,3):
            block=[w for w in windows if w["pair"]==i and (path==-1 or w["path"]==path)]
            arms=[sorted((w for w in block if w["trace"]==flag),key=lambda w:w["path"]) for flag in (0,1)]
            for g in arms:
                require([w["path"] for w in g]==(list(range(4)) if path==-1 else [path]),"unbalanced arms")
            require(all(a["phase"]==b["phase"] and a["zlib"]==b["zlib"] for a,b in zip(*arms)),"pair mismatch")
            a,b=map(costs,arms)
            result.append(dict(pair=i,path=path,baseline=arms[0][0]["fork"],observed=arms[1][0]["fork"],
                               base_mean=a["mean"],trace_mean=b["mean"],
                               **{k:round(b[k]-a[k],3) for k in a}))
    return result


def summary(ticks,windows):
    records=[]
    for flag in (0,1):
        group=[t for t in ticks if t["trace"]==flag]
        runs=[w for w in windows if w["trace"]==flag]
        whole=prev.common.summary([dict(t,path=-1) for t in group],[dict(w,path=-1) for w in runs],
                                  column="path",modes=(-1,))
        whole[0].update(serial=round(fmean(w["serial"] for w in runs)/12,2),
                        over_budget=sum(w["serial"]>12*LIMIT for w in runs))
        for s in whole+prev.summary(group,runs):
            if s["scope"]=="save":
                g=[t for t in group if t["row"]>=0 and (s["path"]==-1 or t["path"]==s["path"])]
                s["compress10ms"]=sum(t["compress"]>=10_000_000 for t in g)
            records.append(dict(trace=flag,**s))
    return records


def attribution(details):
    result=[]
    for path in (-1,0,1,2,3):
        rows=[d for d in details if path==-1 or d["path"]==path]
        require(len(rows)==(192 if path==-1 else 48),"metadata samples")
        top=sorted(rows,key=lambda d:-d["metadata"])[:(len(rows)+19)//20]
        for scope,group in [("all",rows),("top5pct",top),("over50",[d for d in rows if d["wall"]>LIMIT])]:
            if not group:
                continue
            avg={k:round(fmean(d[k] for d in group),3) for k in
                 ("wall","metadata","compress",*PARTS,*EXTRA,"unclassified","bytes1","bytes2")}
            result.append(dict(path=path,scope=scope,samples=len(group),
                               first_longer=sum(d["write1"]>d["write2"] for d in group),
                               first10ms=sum(d["write1"]>=10_000_000 for d in group),
                               second10ms=sum(d["write2"]>=10_000_000 for d in group),**avg))
    return result


def report(root,out):
    provenance(root)
    ticks,batches,windows,others,details,coverage=[],[],[],[],[],[]
    for i,trace in enumerate(OBS):
        runs=list(measure(root,i))
        if trace:
            rows,rec=inspect(root,i,runs)
            details.extend(rows)
            coverage.append(rec)
        for ts,bs,w,bg,ws in runs:
            ticks.extend(ts)
            batches.extend(bs)
            windows.append(w)
            others.extend(bg)
    args=compare(windows)
    stats=summary(ticks,windows)
    attrs=attribution(details)
    require(len(ticks)==2304 and len(details)==192 and len(batches)==384,"tick coverage")
    lookup={(t["pair"],t["tick"]):t for t in ticks if not t["trace"]}
    for d in details:
        baseline=lookup[d["pair"],d["tick"]]
        require(baseline["path"]==d["path"],"wrong control")
        for k in ("wall","metadata","compress","replace","serialize"):
            d["base_"+k]=baseline[k]
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in (("summary",stats),("windows",windows),("ticks",ticks),("batches",batches),
                      ("pairs",args),("coverage",coverage),("details",details),("attribution",attrs)):
        save(out,name,rows)
    save(out,"other",others,("fork","phase","trace","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    template=Path(__file__).with_name("file_view.html").read_text(encoding="utf8")
    data=json.dumps(dict(rows=details,pairs=args),separators=(",",":"))
    (out/"files.html").write_text(template.replace("__DATA__",data),encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",sum(w["writes"] for w in windows),"writes,",
          sum(r["level_writes"] for r in coverage),"level writes,",sum(r["target_writes"] for r in coverage),
          "region writes and",len(others),"other submissions")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
