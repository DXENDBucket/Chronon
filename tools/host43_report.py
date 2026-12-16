"""Reconcile all submitted versions, RegionFile transitions and paired in-server ticks."""
import argparse
from bisect import bisect_left
import csv
import host43_pack as archive
import hashlib
import json
from pathlib import Path
from statistics import fmean,median
import zipfile

import host43_repeat as repeat
import host43_runs as host
from entity_nbt import take,number,decode,region,location
from factor_report import read,require,save
from sync_report import groups
from entities_report import describe,fixture,ms,versions,verify_names

FORKS=6
BLOCK=25
FIRST=100
ARMS=("012","021","102","120","201","210")


def schedule(f):
    for t in range(70,76):
        yield t,3,(t-70)//2,(t-70)%2
    for t in range(80,92):
        yield t,-1,0,t-79
    for j,delta in enumerate((0,1,5,2,4,3)):
        m=(f+delta)%6
        for k,arm in enumerate(ARMS[f]):
            for r in range(BLOCK):
                yield FIRST+BLOCK*(3*j+k)+r,m,(int(arm)+m)%3,r


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    with zipfile.ZipFile(host.SNAP) as z:
        seed=json.loads(z.read("seed.json"))
    require(meta["seed"]==seed and meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS,"source or host")
    require(tuple(meta["orders"])==host.ORDERS==ARMS and meta["checked"]==["538"]*6,"arm order or reload")
    require(meta["classes"]==meta["control"] and all("research/deadlines/mixin/"+k+".class" in meta["classes"]
            for k in host.MIXINS),"classes")
    require(set(meta["files"])=={f"{f}/{name}" for f in range(FORKS)
            for name in ("ticks.csv","writes.csv","records.gz","images.gz")},"trace coverage")
    archive.check(root,meta["files"])


def clock(f,rows):
    require([(s["tick"],s["mode"],s["arm"],s["row"]) for s in rows]==list(schedule(f)),"schedule")
    end=0
    for s in rows:
        m,r=s["mode"],s["row"]
        active=m>=0 and r<=12
        flush=active and (r==0 or m>=3)
        n=20 if r==0 else (0,1,20)[m%3] if active else 0
        require(s["changes"]==n and s["requests"]==20*active,"changes or stores")
        require(end<=s["begin"]<=s["edited"]<=s["saved"]<=s["end"] and
                all(v>=0 for k,v in s.items() if k!="mode"),"tick range")
        require(s["forces"]==int(flush) and s["forced"]<=s["wait1"] and
                s["wait0"]+s["wait1"]<=s["saved"]-s["edited"],"synchronization")
        if flush:
            require(s["edited"]<=s["wait_begin"]<=s["wait_end"]<=s["saved"] and
                    s["wait_end"]-s["wait_begin"]==s["wait1"],"flush interval")
        require(not (s["qout"] and (flush or r==24)) and not (r==0 and s["qin"]),"unfinished queue")
        s.update(fork=f,part="warm" if s["tick"]<76 else "prime" if r==0 else "follow" if r>12 else "active")
        end=s["end"]
    return {s["tick"]:s for s in rows}


def validate(w,s,old,raw,frame):
    require(s["edited"]<=w["start"]<=w["submit"]<=w["sent"]<=w["returned"]<=s["saved"] and
            w["submit"]<=w["enter"]<=w["leave"]<=w["done"] and w["sent"]<=w["done"],"submit or storage order")
    require(w["done"]<=s["saved"] or s["mode"]<3 and s["row"]!=0,"late callback")
    require(w["lo"]<=w["stamp"]<=w["hi"] and w["location"]&255==1 and w["location"]>>8>=2,"stamp or sector")
    action=w["action"]
    hit=action>=2
    require(w["overlap"] in (0,1) and (action==0 if s["arm"]==0 else action in (1,2,3)),"route")
    if old:
        last,previous,record=old
        require(w["old"]==last["location"] and w["old_stamp"]==last["stamp"],"stale location")
        if hit:
            require(not w["overlap"] and last["done"]<=w["submit"] and previous==raw,"unsafe hit")
        if s["arm"] and not w["overlap"] and previous==raw:
            require(hit,"unexplained miss")
    else:
        require(not hit and not w["overlap"],"cold hit")
    if hit:
        require(w["old"]==w["location"] and not any(w[k] for k in ("size","offset","data0","data1")),"hit moved")
        require((action==3)==(s["arm"]==2 and w["old_stamp"]==w["stamp"]),"header decision")
        frame=record
    else:
        require(w["old"]!=w["location"] and w["offset"]==4096*(w["location"]>>8) and
                w["enter"]<=w["data0"]<=w["data1"]<=w["head0"] and decode(frame)==raw,"payload")
    if action==3:
        require(w["head0"]==w["head1"]==0,"unexpected header")
    else:
        require(w["enter"]<=w["head0"]<=w["head1"]<=w["leave"],"missing header")
    return frame

def trace(f,base,times):
    from functools import lru_cache
    check_name=lru_cache(maxsize=2048)(verify_names)
    events=read(base/"writes.csv")
    expected=[s["tick"] for s in times.values() for _ in range(s["requests"])]
    require([(w["id"],w["tick"]) for w in events]==list(enumerate(expected)),"submission coverage")
    require(all(a["returned"]<=b["start"] and a["done"]<=b["done"]
                for a,b in zip(events,events[1:])),"submission or callback order")
    keys=list(fixture())
    versions_by_tick={t:versions(f,s["mode"],s["row"]) for t,s in times.items() if s["requests"]}
    seen=set()
    reference={}
    order=None
    last={}
    snapshots={}
    prev_leave=0
    for s in times.values():
        for k in ("service","in_wait","worker_cpu","worker_alloc","data","heads","bytes","raw","hits","overlap",
                  "after","store","skipped","data_ns","head_ns","callback","latest"):
            s[k]=0
    with archive.binary(base,"records") as src:
        for w in events:
            s=times[w["tick"]]
            k=w["slot"]
            require(k in range(20) and (w["tick"],k) not in seen and w["worker"]>0 and
                    prev_leave<=w["enter"],"duplicate slot or unordered writer")
            prev_leave=w["leave"]
            seen.add((w["tick"],k))
            if s["row"]==0 and w["id"]%20==0:
                last.clear()
            if w["id"]%20==0:
                slots=[x["slot"] for x in events[w["id"]:w["id"]+20]]
                if order is None:
                    order=slots
                require(order==slots,"changed submission order")
            raw=take(src,number(src))
            s["raw"]+=len(raw)
            frame=take(src,w["size"])
            check_name(raw,keys[k],versions_by_tick[w["tick"]][k])
            frame=validate(w,s,last.get(k),raw,frame)
            if s["tick"]>=FIRST:
                prior_record=reference.setdefault((s["mode"],s["row"],k),(raw,frame))
                require(prior_record==(raw,frame),"different intermediate content across arms")
            last[k]=(w,raw,frame)
            if s["row"]==12 and len(seen)%20==0:
                snapshots[s["tick"]+12]=dict(last)
            s["store"]+=w["returned"]-w["start"]
            s["service"]+=w["leave"]-w["enter"]
            s["in_wait"]+=max(0,min(s["wait_end"],w["leave"])-max(s["wait_begin"],w["enter"]))
            s["worker_cpu"]+=w["worker_cpu"]
            s["worker_alloc"]+=w["worker_alloc"]
            s["data"]+=w["size"]>0
            s["heads"]+=w["action"]!=3
            s["data_ns"]+=w["data1"]-w["data0"]
            s["head_ns"]+=w["head1"]-w["head0"]
            s["bytes"]+=w["size"]+8192*(w["action"]!=3)
            s["hits"]+=w["action"]>=2
            s["skipped"]+=w["action"]==3
            s["overlap"]+=w["overlap"]
            s["after"]=max(s["after"],w["done"]-s["end"])
            s["callback"]+=w["done"]-w["submit"]
            s["latest"]=max(s["latest"],w["done"]-s["begin"])
        require(not src.read(1),"extra versions")
    for s in times.values():
        require(s["in_wait"]<=s["wait1"] and s["data_ns"]+s["head_ns"]<=s["service"] and
                s["worker_alloc"]>=0 and s["worker_cpu"]>=0,"overlap accounting")
    return snapshots


def images(f,base,times,snapshots):
    cuts=[]
    keys=list(fixture())
    with archive.binary(base,"images") as stream:
        for t,latest in snapshots.items():
            require(number(stream)==t and times[t]["row"]==24,"checkpoint order")
            data=take(stream,number(stream))
            records=region(data)
            require(set(records)==set(keys) and len(latest)==20,"image coverage")
            m,a=times[t]["mode"],times[t]["arm"]
            for k,(w,raw,frame) in latest.items():
                pos=keys[k]
                off,n,stamp=location(data,pos)
                require(n==1 and off==4096*(w["location"]>>8) and stamp==w["stamp"] and
                        records[pos]==frame and w["done"]<=times[t]["end"],"image vs record")
                cuts.append(dict(fork=f,mode=m,arm=a,slot=k,x=192+pos%32,z=192+pos//32,
                                 location=off,stamp=stamp,sha256=hashlib.sha256(raw).hexdigest(),
                                 frame_sha256=hashlib.sha256(frame).hexdigest()))
        require(not stream.read(1) and len(cuts)==360,"image count")
    for _,block in groups(cuts,["mode","slot"]):
        require(len(block)==3 and len({(r["sha256"],r["frame_sha256"]) for r in block})==1,
                "different final record across arms")
    return cuts


def load(root,f):
    base=root/str(f)
    times=clock(f,read(base/"ticks.csv"))
    snapshots=trace(f,base,times)
    return list(times.values()),images(f,base,times,snapshots)

def metrics(batch):
    out=describe(batch)
    def avg(k):
        return fmean(s[k] for s in batch)
    for k in ("wait0","wait1","in_wait","service","store","data_ns","head_ns","forced","after","latest","worker_cpu"):
        out[k.removesuffix("_ns")+"_ms"]=ms(avg(k))
    out.update(outside_ms=ms(fmean(s["end"]-s["begin"]-s["wait1"] for s in batch)),
               completed_ms=ms(fmean(max(s["end"]-s["begin"],s["latest"]) for s in batch)),
               worker_alloc_B=round(avg("worker_alloc")),written_B=round(avg("bytes"),2),peak_raw_B=max(s["raw"] for s in batch),
               peak_qin=max(s["qin"] for s in batch),
               callback_ms=ms(avg("callback")/20),peak_qout=max(s["qout"] for s in batch),
               late_callbacks=sum(s["after"]>0 for s in batch))
    for k in ("requests","data","heads","hits","skipped","overlap","forces"):
        out[k]=sum(s[k] for s in batch)
    return out


def comparisons(windows):
    pairs=[]
    for (f,m),rows in groups(windows,["fork","mode"]):
        by_arm={s["arm"]:s for s in rows}
        require(len(rows)==len(by_arm)==3,"incomplete pair")
        for before,after in ((0,1),(0,2),(1,2)):
            a,b=by_arm[before],by_arm[after]
            changes={k:round(a[k]-b[k],6) for k in ("mean_ms","wait1_ms","in_wait_ms","outside_ms",
                    "save_ms","p95_ms","completed_ms","after_ms","worker_alloc_B","alloc_B","window_ms")}
            pairs.append(dict(fork=f,mode=m,base=before,arm=after,**changes))
    effects=[]
    for (mode,base,arm),block in groups(pairs,["mode","base","arm"]):
        d=[s["mean_ms"] for s in block]
        wait=[s["wait1_ms"] for s in block]
        leave=[fmean(d[:i]+d[i+1:]) for i in range(FORKS)]
        mean=fmean(w["mean_ms"] for w in windows if w["mode"]==mode and w["arm"]==base)
        require(len(block)==FORKS,"missing fork")
        effects.append(dict(mode=mode,base=base,arm=arm,n=len(d),wins=sum(x>0 for x in d),
              wait_wins=sum(x>0 for x in wait),p95_wins=sum(x["p95_ms"]>0 for x in block),
              saved_pct=round(fmean(d)*100/mean,2),median_ms=round(median(d),6),
              min_ms=min(d),max_ms=max(d),leave_min_ms=round(min(leave),6),leave_max_ms=round(max(leave),6),
              **{k:round(fmean(r[k] for r in block),6) for k in changes}))
    return pairs,effects


def tables(root):
    ticks=[]
    cuts=[]
    for f in range(FORKS):
        rows,images=load(root,f)
        ticks.extend(rows)
        cuts.extend(images)
    active=[s for s in ticks if s["part"]=="active" and s["mode"]>=0]
    summary=[dict(mode=m,arm=a,part=p,**metrics(g)) for (m,a,p),g in groups(ticks,["mode","arm","part"])]
    windows=[]
    tails=[]
    full=[s for s in ticks if s["tick"]>=FIRST]
    for (f,m,a),block in groups(full,["fork","mode","arm"]):
        rows=block[1:13]
        require([s["row"] for s in block]==list(range(BLOCK)),"window length")
        window=ms(sum(s["end"]-s["begin"] for s in block))
        windows.append(dict(fork=f,mode=m,arm=a,start=rows[0]["tick"],window_ms=window,**metrics(rows)))
        worst=max(s["end"]-s["begin"] for s in rows)
        for s in rows:
            wall=s["end"]-s["begin"]
            if wall==worst or wall>50_000_000:
                tails.append(dict(fork=f,mode=m,arm=a,tick=s["tick"],worst=int(wall==worst),wall_ms=ms(wall),
                    save_ms=ms(s["saved"]-s["edited"]),wait_ms=ms(s["wait1"]),in_wait_ms=ms(s["in_wait"]),
                    force_ms=ms(s["forced"]),data_ms=ms(s["data_ns"]),head_ms=ms(s["head_ns"]),
                    other_ms=ms(wall-s["wait1"]),qout=s["qout"],after_ms=ms(s["after"])))
    pairs,effects=comparisons(windows)
    for s in active:
        s["advance"]=int(s["heads"]>s["data"])
    seconds=[dict(mode=m,advance=h,**metrics(g)) for (m,h),g in groups(
        [s for s in active if s["arm"]==2 and s["hits"]],["mode","advance"])]
    return dict(summary=summary,windows=windows,pairs=pairs,effects=effects,tails=tails,images=cuts,seconds=seconds)


def file_events(path,rows):
    spans={}
    io=[]
    with path.open(encoding="utf8") as stream:
        for e in csv.DictReader(stream):
            t,start,length,n=[int(e[k]) for k in ("tick","start","duration","bytes")]
            name,target=e["event"],e["target"]
            require(length>=0 and n>=0,"JFR range")
            if name=="chronon.Tick43":
                require(t not in spans,"duplicate Tick event")
                spans[t]=(start,start+length)
            else:
                require(name in ("jdk.GCPhasePause","jdk.FileForce","jdk.FileWrite") and t==0,"JFR event")
                io.append((start,start+length,name,target,n))
    require(set(spans)=={s["tick"] for s in rows},"JFR coverage")
    io.sort()
    start_times=[e[0] for e in io]
    end=0
    for s in rows:
        begin,stop=spans[s["tick"]]
        require(end<=begin<stop,"JFR clock")
        end=stop
        if not s["forces"]:
            continue
        # Only synchronized calls are contained within a tick. Never assign asynchronous
        # writes to a submission by the wall clock of the write.
        events=io[bisect_left(start_times,begin):bisect_left(start_times,stop)]
        writes=[e for e in events if e[3]=="fixture" and e[2]=="jdk.FileWrite"]
        forces=[e for e in events if e[3]=="fixture" and e[2]=="jdk.FileForce"]
        require(len(writes)==s["data"]+s["heads"] and sum(e[4] for e in writes)==s["bytes"] and
                len(forces)==1 and all(e[1]<=stop for e in writes+forces),"JFR vs channel")
        pauses=[max(0,min(stop,b)-max(begin,a)) for a,b,name,_,_ in io
                if name=="jdk.GCPhasePause" and a<stop and b>begin]
        other=[min(stop,b)-a for a,b,name,target,_ in events if target!="fixture" and name.startswith("jdk.File")]
        yield dict(tick=s["tick"],mode=s["mode"],arm=s["arm"],part=s["part"],
                   repeat_ms=ms(s["end"]-s["begin"]),repeat_wait_ms=ms(s["wait1"]),
                   span_ms=ms(stop-begin),writes=len(writes),written_B=s["bytes"],
                   write_ms=ms(sum(e[1]-e[0] for e in writes)),max_write_ms=ms(max((e[1]-e[0] for e in writes),default=0)),
                   force_ms=ms(forces[0][1]-forces[0][0]),other_file_max_ms=ms(max(other,default=0)),
                   gc_pause_ms=ms(sum(pauses)))


def diagnostic(root):
    folder=root/"repeat"
    meta=json.loads((folder/"manifest.json").read_text())
    f=repeat.FORK
    require(meta["fork"]==f and meta["sources"]==repeat.sources() and meta["checked"]=="538" and
            meta["main"]==host.lab.digest(root/"runs/manifest.json"),"repeat provenance")
    require(set(meta["files"])=={f"{f}/{name}" for name in
            ("ticks.csv","writes.csv","records.gz","images.gz","events.csv")},"repeat files")
    archive.check(folder,meta["files"])
    rows,_=load(folder,f)
    main=clock(f,read(root/"runs"/str(f)/"ticks.csv"))
    results=[]
    for r in file_events(folder/str(f)/"events.csv",rows):
        s=main[r["tick"]]
        results.append(dict(**r,main_ms=ms(s["end"]-s["begin"]),main_wait_ms=ms(s["wait1"])))
    return results


def report(root,out):
    folder=root/"runs"
    provenance(folder)
    result=tables(folder)
    result["diagnostic"]=diagnostic(root)
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in result.items():
        save(out,name,rows)
    view=dict(summary=[s for s in result["summary"] if s["part"]=="active" and s["mode"]>=0],
              pairs=result["pairs"],effects=result["effects"])
    html=Path(__file__).with_name("host43_view.html").read_text(encoding="utf8")
    (out/"host.html").write_text(html.replace("__DATA__",json.dumps(view,separators=(",",":"))),
                                 encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report(args.root,args.output)
