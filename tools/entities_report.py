"""Reconcile entity identities, complete ordered NBT, compressed records and live region images."""
import argparse
from collections import Counter
from functools import lru_cache
import gzip
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import fmean
import zipfile

import entities_runs as host
from entity_nbt import compound,contents,decode,location,number,region,take
from factor_report import read,require,save
from sync_report import groups

MS=1_000_000
TRACE=(1,0,0,1,1,0)
PLANS=("032514","415302","254130")
SLOTS=20
STEPS=12


def provenance(folder):
    m=json.loads((folder/"manifest.json").read_text())
    with zipfile.ZipFile(host.SNAP) as z:
        seed=json.loads(z.read("seed.json"))
    require(m["seed"]==seed and m["sources"]==host.sources() and m["flags"]==host.lab.FLAGS,"source or host")
    require(tuple(m["orders"])==host.ORDERS==TRACE and m["checked"]==["286"]*6,"order or restart")
    require(m["classes"]==m["control"] and all("research/deadlines/mixin/"+k+".class" in m["classes"]
            for k in host.MIXINS),"classes")
    require(m["files"]=={f"{i}/{name}":host.lab.digest(folder/str(i)/name)
            for i in range(6) for name in ("ticks.csv","writes.csv","records.gz","images.gz")},"raw files")


@lru_cache(maxsize=1)
def fixture():
    with zipfile.ZipFile(host.SNAP) as z:
        slots=region(z.read("world/entities/r.6.6.mca"))
    expected={i:{u:e[b"id"] for u,e in contents(decode(record),i).items()} for i,record in slots.items()}
    require(len(expected)==SLOTS and len({u for a in expected.values() for u in a})==57,"fixture drift")
    return expected


def versions(f,mode,r):
    v=[0]*SLOTS
    if mode%3==1:
        for step in range(r):
            v[(step+7*(f//2))%SLOTS]=step+1
    elif mode%3==2:
        v=[r]*SLOTS
    return v


def verify_names(raw,i,v):
    expected=fixture()[i]
    entities=contents(raw,i)
    require({u:e[b"id"] for u,e in entities.items()}==expected,"entity UUID, type or chunk")
    for uid,item in entities.items():
        name=(8,f'"chronon41-{100+v}"'.encode()) if v and uid==min(expected) else None
        require(item.get(b"CustomName")==name,"wrong name")


def clock(f,ticks):
    plan=[(t,-1,t-79) for t in range(80,92)]
    for phase,mode in enumerate(PLANS[f//2]):
        plan.extend((100+phase*32+r,int(mode),r) for r in range(25))
    require([(t["tick"],t["mode"],t["row"]) for t in ticks]==plan,"schedule")
    end=0
    for s in ticks:
        r,m=s["row"],s["mode"]
        edit=m>=0 and r<=STEPS
        flush=edit and (r==0 or m>=3)
        n=SLOTS if r==0 else (0,1,SLOTS)[m%3] if edit else 0
        require(s["changes"]==n and s["requests"]==SLOTS*int(edit and TRACE[f]),"change or request count")
        require(end<=s["begin"]<=s["edited"]<=s["saved"]<=s["end"] and
                all(v>=0 for k,v in s.items() if k!="mode"),"tick clock")
        require(s["forces"]==int(flush and TRACE[f]) and
                s["forced"]<=s["wait1"] and s["wait0"]+s["wait1"]<=s["saved"]-s["edited"],"sync clock")
        require(not ((flush or r==24) and s["qout"] or not TRACE[f] and (s["qin"] or s["qout"])),"queue")
        end=s["end"]
    return {t["tick"]:t for t in ticks}


def audit_write(s,w):
    require(s["edited"]<=w["start"]<=w["submit"]<=w["sent"]<=w["returned"]<=s["saved"],"entity store clock")
    require(w["submit"]<=w["enter"]<=w["data0"]<=w["data1"]<=w["head0"]<=w["head1"]<=w["leave"]<=w["done"]
            and w["sent"]<=w["done"],"file or callback clock")
    require(w["done"]<=s["saved"] or s["mode"]<3 and s["row"]!=0,"late flush")
    require(w["size"]>5,"missing physical record")


def audit_header(header,previous,i,w):
    offset,sectors,stamp=location(header,i)
    require(offset==w["offset"] and offset>=8192 and sectors==1 and w["size"]<=4096,"sector or offset")
    if previous:
        for k in (0,4096):
            a=k+4*i
            require(header[k:a]==previous[k:a] and header[a+4:k+4096]==previous[a+4:k+4096],"unrelated header edit")
    return stamp


def ms(ns):
    return round(ns/MS,6)


def trace(f,base,times):
    writes=read(base/"writes.csv")
    expected=[s["tick"] for s in times.values() for _ in range(s["requests"])]
    require([(w["id"],w["tick"]) for w in writes]==list(enumerate(expected)),"trace coverage")
    keys=list(fixture())
    previous=None
    sector={}
    latest={}
    snapshots={}
    results=[]
    seen=set()
    prev_end=0
    with gzip.open(base/"records.gz") as stream:
        for w in writes:
            s=times[w["tick"]]
            audit_write(s,w)
            r,k=s["row"],w["slot"]
            require(k in range(SLOTS) and (w["tick"],k) not in seen,"duplicate or unknown slot")
            seen.add((w["tick"],k))
            i=keys[k]
            raw=take(stream,number(stream))
            frame=take(stream,w["size"])
            header=take(stream,8192)
            require(raw==decode(frame) and prev_end<=w["enter"],"ordered file contents")
            prev_end=w["leave"]
            stamp=audit_header(header,previous,i,w)
            previous=header
            sector[i]=w["offset"]
            require(len(set(sector.values()))==len(sector),"sector overlap")
            version=versions(f,s["mode"],r)[k]
            verify_names(raw,i,version)
            if r:
                old,record,end,off,ts=latest[i]
                same=raw==old
                results.append(dict(fork=f,mode=s["mode"],row=r,slot=k,version=version,order=w["id"]%SLOTS,
                    raw_equal=int(same),frame_equal=int(record==frame),same_size=int(len(record)==len(frame)),confirmed=int(end<=w["submit"]),
                    moved=int(off!=w["offset"]),stamp_changed=int(ts!=stamp),size=w["size"],
                    raw_size=len(raw),store=w["returned"]-w["start"],serialize=w["submit"]-w["start"],
                    service=w["leave"]-w["enter"],data=w["data1"]-w["data0"],header=w["head1"]-w["head0"],
                    response=w["done"]-w["submit"],done=w["done"]))
            latest[i]=(raw,frame,w["done"],w["offset"],stamp)
            if r==STEPS and w["id"]%SLOTS==SLOTS-1:
                snapshots[s["mode"]]=(header,dict(latest))
        require(not stream.read(1),"trailing trace data")
    return results,snapshots


def images(f,base,times,snapshots):
    out=[]
    with gzip.open(base/"images.gz") as stream:
        for s in times.values():
            if s["row"]!=24:
                continue
            require(number(stream)==s["tick"],"image clock")
            data=take(stream,number(stream))
            frames=region(data)
            m=s["mode"]
            require(frames.keys()==fixture().keys(),"image coverage")
            if TRACE[f]:
                header,latest=snapshots[m]
                require(data[:8192]==header and all(latest[i][1]==rec and latest[i][2]<=s["end"]
                        for i,rec in frames.items()),"file differs from trace")
            for k,(i,rec) in enumerate(frames.items()):
                version=versions(f,m,STEPS)[k]
                raw=decode(rec)
                verify_names(raw,i,version)
                out.append(dict(fork=f,mode=m,slot=k,x=192+i%32,z=192+i//32,version=version,
                                sha256=hashlib.sha256(raw).hexdigest(),frame_sha256=hashlib.sha256(rec).hexdigest(),raw=raw))
        require(not stream.read(1),"trailing image")
    return out


def load(folder,f):
    base=folder/str(f)
    times=clock(f,read(base/"ticks.csv"))
    results,snapshots=trace(f,base,times)
    return list(times.values()),results,images(f,base,times,snapshots)

def permutations(a,b):
    # A diagnostic comparison only. Never sort in the cache eligibility calculation.
    if a==b:
        return 0
    left,right=compound(a),compound(b)
    xs,ys=(v[b"Entities"][1][1] for v in (left,right))
    require(len(xs)==len(ys),"paired entity count")
    changed=0
    for x,y in zip(xs,ys):
        if x==y:
            continue
        for e in (x,y):
            attrs=e[b"attributes"][1][1]
            require(len({attr[b"id"] for attr in attrs})==len(attrs),"ambiguous attributes")
            attrs.sort(key=lambda attr:attr[b"id"])
        changed+=1
    require(left==right,"unexpected paired state difference")
    return changed


def compare(images):
    rows=[]
    for (pair,mode,k),ab in groups(images,["pair","mode","slot"]):
        off,on=sorted(ab,key=lambda r:TRACE[r["fork"]])
        changed=permutations(off["raw"],on["raw"])
        rows.append(dict(pair=pair,mode=mode,slot=k,x=on["x"],z=on["z"],version=on["version"],
                         raw_equal=int(on["raw"]==off["raw"]),reordered=changed,
                         off_sha256=off["sha256"],on_sha256=on["sha256"],
                         frame_equal=int(on["frame_sha256"]==off["frame_sha256"])))
    return rows


def describe(ticks):
    times=sorted(s["end"]-s["begin"] for s in ticks)
    def p(k):
        return ms(times[ceil(k*len(times)/100)-1])
    return dict(n=len(ticks),mean_ms=ms(fmean(times)),p50_ms=p(50),p95_ms=p(95),p99_ms=p(99),
                over50=sum(t>50*MS for t in times),over50_pct=round(100*sum(t>50*MS for t in times)/len(times),3),
                save_ms=ms(fmean(s["saved"]-s["edited"] for s in ticks)),
                cpu_ms=ms(fmean(s["cpu"] for s in ticks)),alloc_B=round(fmean(s["alloc"] for s in ticks)),
                heap_peak_B=max(s["heap"] for s in ticks))


def summarize(events,ticks):
    hit=[e for e in events if e["raw_equal"] and e["frame_equal"] and e["confirmed"]]
    def per(key):
        return ms(sum(e[key] for e in events)/len(ticks))
    def traffic(seq):
        return sum(8192+e["size"] for e in seq)
    return dict(records=len(events),same_nbt=sum(e["raw_equal"] for e in events),
                same_frame=sum(e["frame_equal"] for e in events),confirmed_equal=len(hit),
                same_size_changed=sum(e["same_size"] and not e["raw_equal"] for e in events),
                moved=sum(e["moved"] for e in events),stamp_changed=sum(e["stamp_changed"] for e in events),
                headers_B=8192*len(events),total_B=traffic(events),duplicate_B=traffic(hit),
                raw_peak_B=max(sum(e["raw_size"] for e in batch) for _,batch in groups(events,["fork","row"])),
                service_ms=per("service"),data_ms=per("data"),header_ms=per("header"),
                serialize_ms=per("serialize"),store_ms=per("store"),callback_ms=ms(fmean(e["response"] for e in events)),
                wait0_ms=ms(fmean(t["wait0"] for t in ticks)),wait1_ms=ms(fmean(t["wait1"] for t in ticks)),
                force_ms=ms(fmean(t["forced"] for t in ticks)),peak_qout=max(t["qout"] for t in ticks),
                after_ms=ms(fmean(max(0,t["last"]-t["end"]) for t in ticks)))


def collect(folder):
    ticks,events,images=[],[],[]
    for f in range(6):
        ts,ev,im=load(folder,f)
        for e in ev:
            e["fork"]=f
        for d in im:
            d["pair"]=f//2
        last={key:max(e["done"] for e in batch) for key,batch in groups(ev,["mode","row"])}
        for s in ts:
            s.update(fork=f,trace=TRACE[f],last=last.get((s["mode"],s["row"]),0))
        ticks.extend(ts)
        events.extend(ev)
        images.extend(im)
    return ticks,events,compare(images)


def tables(ticks,events,states):
    measured=[s for s in ticks if 1<=s["row"]<=STEPS]
    for s in ticks:
        s["part"]="prep" if not s["row"] else "follow" if s["row"]>STEPS else "active"
    summary=[dict(trace=trace,mode=m,part=part,**describe(rows))
             for (trace,m,part),rows in groups(ticks,["trace","mode","part"])]
    windows=[dict(fork=f,pair=f//2,trace=TRACE[f],mode=m,**describe(rows))
             for (f,m),rows in groups(measured,["fork","mode"])]
    pairs=[]
    for (pair,m),ab in groups(windows,["pair","mode"]):
        off,on=sorted(ab,key=lambda r:r["trace"])
        cuts=[r for r in states if r["pair"]==pair and r["mode"]==m]
        pairs.append(dict(pair=pair,mode=m,off=off["fork"],on=on["fork"],
                          delta_ms=round(on["mean_ms"]-off["mean_ms"],6),
                          delta_cpu_ms=round(on["cpu_ms"]-off["cpu_ms"],6),
                          delta_alloc_B=on["alloc_B"]-off["alloc_B"],
                          image_differences=sum(1-r["raw_equal"] for r in cuts),
                          reordered=sum(r["reordered"] for r in cuts)))
    flow=[]
    for f in (-1,0,3,4):
        for m in range(6):
            ev=[e for e in events if e["mode"]==m and f in (-1,e["fork"])]
            ts=[s for s in measured if s["trace"] and s["mode"]==m and f in (-1,s["fork"])]
            flow.append(dict(fork=f,mode=m,**summarize(ev,ts)))
    return dict(summary=summary,windows=windows,pairs=pairs,flow=flow,images=states)


def report(root,out):
    folder=root/"runs"
    provenance(folder)
    ticks,events,states=collect(folder)
    result=tables(ticks,events,states)
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in result.items():
        save(out,name,rows)
    chart=[]
    for (f,m),rows in groups(events,["fork","mode"]):
        flow=next(r for r in result["flow"] if r["fork"]==f and r["mode"]==m)
        cells=[[e[k] for k in ("slot","row","raw_equal","frame_equal","confirmed","size","moved","stamp_changed",
                                "version","order","same_size")] for e in rows]
        chart.append(dict(f=f,m=m,flow=flow,cells=cells))
    page=Path(__file__).with_name("entities_view.html").read_text(encoding="utf8")
    data=dict(runs=chart,slots=[[192+i%32,192+i//32,len(v)] for i,v in fixture().items()])
    (out/"entities.html").write_text(page.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                     encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report(args.root,args.output)
