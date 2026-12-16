"""Experiment 40. Reconcile edits, requested saves, storage writes and region snapshots."""
import argparse
from collections import Counter,defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import fmean
import zipfile

import cadence_runs as host
import cadence_quiet
import cadence_paths
from factor_report import read,require,save
from sync_report import groups

MS=1_000_000
TRIALS=(1,0,0,1,1,0)
STARTS=(260,510,760)
STOPS=(510,760,800)
MODES=("natural","request","flush")
IMAGES=(291,494,541,744,791,800)


def provenance(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    with zipfile.ZipFile(host.SNAP) as archive:
        seed=json.loads(archive.read("seed.json"))
    require(meta["seed"]==seed and meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS,
            "snapshot, sources or runtime")
    require(tuple(meta["orders"])==host.ORDERS==TRIALS and meta["checked"]==["801"]*6,
            "observer order or reload")
    require(meta["classes"]==meta["control"] and all("research/deadlines/mixin/"+m+".class" in meta["classes"]
            for m in host.MIXINS),"probe classes")
    require(meta["files"]=={f"{f}/{n}.csv":host.lab.digest(folder/str(f)/(n+".csv"))
                            for f in range(6) for n in ("ticks","changes","writes","disk")},"raw files")


def inputs(f):
    for p,t in enumerate(STARTS):
        base=(f//2+p)%3*140
        for r in range(12):
            for i in range(20):
                yield t+r,base+i,r+1
            for i in range(20):
                yield t+r,base+20*(1+r%6)+i,1+r//6


def check_ticks(f,ticks,changes):
    require([s["tick"] for s in ticks]==list(range(260,801)),"tick order")
    clock={}
    end=0
    for s in ticks:
        t=s["tick"]
        p,r=divmod(t-260,250)
        require((s["phase"],s["row"])==(p,r) and end<=s["begin"]<=s["edited"]<=s["saved"]<=s["end"]
                and min(s.values())>=0 and s["gate"]>=s["blocked"],"tick times or counters")
        require(all(0<=s["left"+str(j)]<=(140 if j<=p else 0) for j in range(3)),"dirty range")
        if not TRIALS[f]:
            require(not any(s[k] for k in ("gate","blocked","requests","qin","qout","other")),"probe leakage")
        clock[t]=s
        end=s["end"]
    require(not any(ticks[-1][k] for k in ("qout","left0","left1","left2")),"undrained final tick")
    require([(e["tick"],e["slot"],e["version"]) for e in changes]==list(inputs(f)),"input sequence")
    last=0
    for e in changes:
        s=clock[e["tick"]]
        require(s["begin"]<=e["at"]<=s["edited"] and e["at"]>=last and e["after"]==1 and
                e["was"] in (0,1) and e["tail"] in (0,1),"edit time or dirty flag")
        last=e["at"]
    return clock


def check_pending(writes):
    for _,a in groups(writes,["group"]):
        require(len({w["slot"] for w in a})==1 and [w["queued"] for w in a]==sorted(w["queued"] for w in a),
                "pending order or key")
        for w in a[:-1]:
            require(not any(w[k] for k in ("entered","begin","end","left","size")) and
                    w["done"]>=a[-1]["left"],"overwritten version")
        w=a[-1]
        require(w["queued"]<=w["entered"]<=w["begin"]<=w["end"]<=w["left"]<=w["done"] and w["size"]>5,
                "missing or inverted region write")


def check_writes(f,clock,changes,writes):
    require(bool(writes)==bool(TRIALS[f]),"trace coverage")
    by_tick=defaultdict(list)
    by_slot=defaultdict(list)
    latest={}
    for e in changes:
        by_tick[e["tick"]].append(e)
    counts=Counter(w["tick"] for w in writes)
    for w in writes:
        by_slot[w["slot"]].append(w)
    require([w["id"] for w in writes]==list(range(len(writes))) and
            [w["tick"] for w in writes]==sorted(w["tick"] for w in writes),"request order")
    pos=0
    for t,s in clock.items():
        require(s["requests"]==counts[t] and s["qin"]<=pos and s["qout"]<=pos+counts[t],"queue counters")
        for e in by_tick[t]:
            latest[e["slot"]]=e["version"]
        for w in writes[pos:pos+counts[t]]:
            require(w["version"]==latest.get(w["slot"]) and w["group"]>0,"wrong requested version")
            require(s["edited"]<=w["requested"]<=w["returned"]<=s["end"] and
                    w["manual"]==int(w["requested"]<s["saved"]) and
                    (not w["manual"] or t==800 or s["phase"]>0 and s["row"]<12),"save interval")
            require(w["requested"]<=w["queued"]<=w["done"] and w["returned"]<=w["done"],"pending time")
            if s["phase"]==2 and w["manual"]:
                require(w["done"]<=s["saved"],"completion beyond flush")
        pos+=counts[t]
    require(pos==len(writes),"extra requests")
    check_pending(writes)
    return by_slot


def check_disk(f,clock,by_slot,disk):
    expected=[]
    for t in IMAGES:
        base=(f//2+clock[t]["phase"])%3*140
        expected.extend((t,i) for i in (range(512) if t==800 else range(base,base+140)))
    require([(d["tick"],d["slot"]) for d in disk]==expected,"image coverage")
    images={}
    for (t,),rows in groups(disk,["tick"]):
        s=clock[t]
        times={(d["before"],d["after"]) for d in rows}
        a,b=times.pop()
        require(not times and not s["qout"] and s["end"]<=a<=b and
                (t==800 or b<=clock[t+1]["begin"]),"image not between ticks")
        for d in rows:
            i=d["slot"]
            final=0 if i>=420 else (12 if i%140<20 else 2)
            require(s["phase"]==d["phase"] and 0<=d["version"]<=final and
                    (t!=800 or d["version"]==final),"image version")
            if TRIALS[f]:
                done=[w for w in by_slot[i] if w["size"] and w["tick"]<=t]
                require(all(w["done"]<=a for w in done) and
                        d["version"]==(done[-1]["version"] if done else 0),"image vs trace")
            images[t,i]=d["version"]
    return images


def load(folder,f):
    ticks,changes,writes,disk=[read(folder/str(f)/(name+".csv")) for name in ("ticks","changes","writes","disk")]
    clock=check_ticks(f,ticks,changes)
    by_slot=check_writes(f,clock,changes,writes)
    images=check_disk(f,clock,by_slot,disk)
    return clock,changes,by_slot,images

def ms(ns):
    return round(ns/MS,6)


def percentile(numbers,p):
    return sorted(numbers)[ceil(p*len(numbers)/100)-1]


def describe(rows):
    wall=[s["end"]-s["begin"] for s in rows]
    return dict(n=len(rows),mean_ms=ms(fmean(wall)),p50_ms=ms(percentile(wall,50)),
                p95_ms=ms(percentile(wall,95)),p99_ms=ms(percentile(wall,99)),
                over50=sum(w>50*MS for w in wall),over50_pct=round(100*sum(w>50*MS for w in wall)/len(wall),3),
                save_ms=ms(fmean(s["saved"]-s["edited"] for s in rows)),
                cpu_ms=ms(fmean(s["cpu"] for s in rows)),alloc_B=round(fmean(s["alloc"] for s in rows)),
                heap_peak_B=max(s["heap"] for s in rows))


def tick_summary(clocks):
    pool=defaultdict(list)
    windows=[]
    for f,clock in enumerate(clocks):
        for p,(start,end) in enumerate(zip(STARTS,STOPS)):
            for kind,lo,hi in (("edits",start,start+12),("follow",start+12,end)):
                rows=[clock[t] for t in range(lo,hi)]
                window=dict(fork=f,trace=TRIALS[f],mode=MODES[p],period=kind,**describe(rows))
                keys=("requests","gate","blocked","other")
                window.update({k:sum(s[k] for s in rows) if TRIALS[f] else "" for k in keys})
                window.update(max_qout=max(s["qout"] for s in rows) if TRIALS[f] else "",
                              left=rows[-1]["left"+str(p)])
                windows.append(window)
                pool[TRIALS[f],MODES[p],kind].extend(rows)
        pool[TRIALS[f],"final","barrier"].append(clock[800])
    summary=[dict(trace=on,mode=mode,period=kind,**describe(rows)) for (on,mode,kind),rows in pool.items()]
    return windows,summary


def pairs(windows,all_images):
    for (_,mode,kind),ab in groups(windows,["pair","mode","period"]):
        a,b=sorted(ab,key=lambda w:w["trace"])
        p=MODES.index(mode)
        t=STARTS[p]+31
        left,right=all_images[a["fork"]],all_images[b["fork"]]
        yield dict(pair=a["pair"],mode=mode,period=kind,off=a["fork"],on=b["fork"],
                   delta_ms=round(b["mean_ms"]-a["mean_ms"],6),
                   delta_cpu_ms=round(b["cpu_ms"]-a["cpu_ms"],6),delta_alloc_B=b["alloc_B"]-a["alloc_B"],
                   early_differences=sum(v!=right[k] for k,v in left.items() if k[0]==t))


def analyze(f,clock,changes,by_slot,images):
    flow=[]
    views=[]
    visibility=[]
    for p,t in enumerate(STARTS):
        base=(p+f//2)%3*140
        for kind,lo,hi,final in (("hot",base,base+20,12),("ring",base+20,base+140,2)):
            ids=dict(fork=f,mode=MODES[p],kind=kind)
            slots=range(lo,hi)
            edits=[e for e in changes if e["slot"] in slots]
            checks=[t+31]+([t+234] if p<2 else [])+[800]
            for cut in checks:
                versions=[images[cut,i] for i in slots]
                visibility.append(dict(**ids,trace=TRIALS[f],tick=cut,unchanged=versions.count(0),
                                       stale=sum(0<v<final for v in versions),latest=versions.count(final),
                                       missing_increments=sum(final-v for v in versions),
                                       phase_dirty=clock[cut]["left"+str(p)]))
            if not TRIALS[f]:
                continue
            requests=[w for i in slots for w in by_slot[i]]
            files=[w for w in requests if w["size"]]
            times=[w["done"]-w["requested"] for w in requests]
            submits=[w for w in requests if w["tick"]<t+12]
            seen={w["slot"] for w in submits}
            finish=[w["done"] for w in files if w["version"]==final]
            require({w["slot"] for w in files if w["version"]==final}==set(slots),"lost final write")
            flow.append(dict(**ids,slots=len(slots),edits=len(edits),already_dirty=sum(e["was"] for e in edits),
                             active_requests=len(submits),active_repeat=len(submits)-len(seen),
                             requests=len(requests),manual=sum(w["manual"] for w in requests),
                             merged=len(requests)-len(files),files=len(files),early_files=sum(w["tick"]<t+12 for w in files),
                             intermediate=sum(w["version"]<final for w in files),
                             outside=sum(w["tick"]>=STOPS[p] for w in files),
                             bytes=sum(w["size"] for w in files),
                             callback_ms=ms(fmean(times)),p95_callback_ms=ms(percentile(times,95)),
                             storage_sum_ms=ms(sum(w["left"]-w["entered"] for w in files)),
                             file_sum_ms=ms(sum(w["end"]-w["begin"] for w in files)),
                             last_ms=ms(max(finish)-clock[t]["begin"])))
            for i in slots:
                views.append(dict(f=f,p=p,i=i,edits=[[e["tick"],e["was"],e["tail"]] for e in edits if e["slot"]==i],
                                  saves=[[w["tick"],w["version"],w["size"],ms(w["done"]-w["requested"])]
                                         for w in by_slot[i]],disk=[[cut,images[cut,i]] for cut in checks]))
    return flow,visibility,views


def report(root,out):
    folder=root/"runs"
    provenance(folder)
    clocks=[]
    images=[]
    flows=[]
    visibility=[]
    views=[]
    for f in range(6):
        data=load(folder,f)
        clocks.append(data[0])
        images.append(data[-1])
        flow,cuts,view=analyze(f,*data)
        flows.extend(flow)
        visibility.extend(cuts)
        views.extend(view)
    windows,summary=tick_summary(clocks)
    for w in windows:
        w["pair"]=w["fork"]//2
    out.mkdir(parents=True,exist_ok=True)
    first=list(cadence_quiet.barriers(root/"diagnostic"))
    second=list(cadence_paths.detail(root/"paths"))
    barriers=[dict(run="paths",**r) for r in second]+[dict(run="diagnostic",**r) for r in first]
    for name,rows in (("windows",windows),("summary",summary),("flow",flows),
                      ("visibility",visibility),("pairs",list(pairs(windows,images))),
                      ("barriers",barriers)):
        save(out,name,rows)
    page=Path(__file__).with_name("cadence_view.html").read_text(encoding="utf8")
    (out/"cadence.html").write_text(page.replace("__DATA__",json.dumps(views,separators=(",",":"))),
                                    encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    report(args.root,args.output)
