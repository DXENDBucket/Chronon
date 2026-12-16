"""Experiment 44. Verify a bounded save probe and isolate observer and layout effects."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import fmean,median
import zipfile

import host43_report as old
import host43_pack as archive
import observer44_runs as host
from entities_report import describe,fixture,ms,versions,verify_names
from entity_nbt import compound,decode,location,number,region,take
from factor_report import read,require,save
from sync_report import groups

FULL=(1<<20)-1
MATCH=(0,3,4)
OBS=("bare","light","jfr")
PARENT=host.prior.EXP


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    with zipfile.ZipFile(host.SNAP) as z:
        require(meta["seed"]==json.loads(z.read("seed.json")),"snapshot")
    require(meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS and
            tuple(meta["orders"])==host.ORDERS==old.ARMS,"driver")
    require([tuple(r) for r in meta["plan"]]==list(host.PLAN),"observer order")
    expected={f"{k}-{f}" for f,k in host.PLAN}
    require(len(expected)==12 and meta["checked"]=={key:"538" for key in expected},"reloads")
    require(meta["classes"]==meta["control"] and all("research/deadlines/mixin/"+m+".class"
            in meta["classes"] for m in host.MIXINS),"classes")
    require(set(meta["files"])=={key+"/"+name for key in expected for name in
            ["ticks.csv","images.gz"]+(["events.csv"] if key.startswith("jfr-") else [])},"archive members")
    archive.check(root,meta["files"])


def unpack(a,b):
    require(0<=a<1<<50 and 0<=b<1<<50,"order encoding")
    return [(n>>offset)&31 for n in (a,b) for offset in range(45,-1,-5)]


def check_mask(s,f):
    r,m,a=s["row"],s["mode"],s["arm"]
    mask=FULL if s["requests"] else 0
    require(s["requested"]==s["done"]==s["stored"]==mask,"unfinished or coalesced submission")
    require(s["overlap"]&~mask==0 and s["hit"]&s["overlap"]==0,"in-flight hit")
    if not mask:
        require(s["low"]==s["high"]==s["last"]==0,"unexpected store")
    else:
        require(s["edited"]<=s["last"] and (not s["forces"] or s["last"]<=s["wait_end"]),"completion time")
    # The input changes exactly one selected animal in each changed chunk.
    changed=(0,1<<((r-1+7*(f//2))%20),FULL)[m%3]
    payload=mask if r==0 or not a else mask & (changed|s["overlap"])
    require(s["payload"]==payload and s["hit"]==mask^payload,"unexpected reuse")
    require(payload&s["header"]==payload and s["header"]&~mask==0 and
            (a==2 or s["header"]==mask),"header obligation")
    s["data"]=payload.bit_count()
    s["heads"]=s["header"].bit_count()
    n=s["bytes"]-s["heads"]*8192
    require(6*s["data"]<=n<=4096*s["data"],"channel bytes")
    s["after"]=max(0,s["last"]-s["end"])


def clock(folder,f,observer):
    rows=read(folder/"ticks.csv")
    if observer=="bare":
        require([(s["tick"],s["mode"],s["arm"],s["row"]) for s in rows]==list(old.schedule(f)),"bare schedule")
        end=0
        for s in rows:
            t,r,m=s["tick"],s["row"],s["mode"]
            n=20 if r==0 else (0,1,20)[m%3] if m>=0 and r<=12 else 0
            require(s["changes"]==n and end<=s["begin"]<=s["end"],"bare inputs")
            require(all(v==0 for k,v in s.items() if k not in (
                "tick","mode","arm","row","changes","begin","end","cpu","alloc","heap")),"bare instrumentation")
            s.update(fork=f,part="warm" if t<76 else "prime" if r==0 else "follow" if r>12 else "active")
            end=s["end"]
    else:
        old.clock(f,rows)
        # Compare with the actual submission order of the same fork from 43.
        ordered=read(PARENT/f"runs/{f}/writes.csv")
        offset=0
        for s in rows:
            check_mask(s,f)
            if s["requests"]:
                order=unpack(s["low"],s["high"])
                require(sorted(order)==list(range(20)) and order==[e["slot"] for e in ordered[offset:offset+20]],
                        "submission order")
                offset+=20
        require(offset==len(ordered)==4800,"coverage")
    for s in rows:
        s["observer"]=observer
    return rows


def snapshots(folder):
    out={}
    with archive.binary(folder,"images") as stream:
        for t in range(124,550,25):
            require(number(stream)==t,"image cut")
            image=take(stream,number(stream))
            records=region(image)
            require(set(records)==set(fixture()),"region coverage")
            used=set()
            for slot in records:
                p,n,stamp=location(image,slot)
                require(n==1 and p not in used and stamp>0,"invalid sector")
                used.add(p)
            out[t]=records
        require(not stream.read(1),"extra image")
    return out

def by_attribute(raw):
    # Secondary diagnostic only. Preserve every value and list order except the
    # permutation of unique attribute IDs on the 57 fixture entities.
    root=compound(raw)
    for entity in root[b"Entities"][1][1]:
        if b"attributes" in entity:
            kind,(element,items)=entity[b"attributes"]
            require(kind==9 and element==10 and len({x[b"id"] for x in items})==len(items),
                    "ambiguous attribute identity")
            items.sort(key=lambda x:x[b"id"])
    return root


def images(folder,f,observer,ticks):
    expected=snapshots(PARENT/f"runs/{f}")
    records=snapshots(folder)
    keys=list(fixture())
    reference={}
    inventory=[]
    for s in ticks:
        if s["row"]!=24:
            continue
        t,m=s["tick"],s["mode"]
        row=records[t]
        require(reference.setdefault(m,row)==row,"in-process frame mismatch")
        names=versions(f,m,12)
        different=0
        reordered=0
        digest=hashlib.sha256()
        for i,slot in enumerate(keys):
            frame=row[slot]
            raw=decode(frame)
            verify_names(raw,slot,names[i])
            digest.update(frame)
            other=decode(expected[t][slot])
            if raw!=other:
                different+=1
                if compound(raw)!=compound(other):
                    require(by_attribute(raw)==by_attribute(other),"unexplained difference from 43")
                    reordered+=1
        inventory.append(dict(observer=observer,fork=f,tick=t,mode=m,arm=s["arm"],records=len(row),
                              changed_bytes_vs43=different,attribute_order_vs43=reordered,
                              frames_sha256=digest.hexdigest()))
    return inventory


def union_ns(spans):
    total=end=0
    for a,b in sorted(spans):
        total+=max(0,b-max(a,end))
        end=max(end,b)
    return total


def recording(folder,f,ticks):
    """Intervals use JFR timestamps only. Overlapping worker calls count once."""
    path=folder/"events.csv"
    sync={r["tick"]:r for r in old.file_events(path,ticks)}
    require(len(sync)==132,"force count")
    spans={}
    events=[]
    with path.open(encoding="utf8") as stream:
        for e in csv.DictReader(stream):
            a=int(e["start"])
            b=a+int(e["duration"])
            if e["event"]=="chronon.Tick43":
                spans[int(e["tick"])]=(a,b)
            else:
                require(e["target"] in ("-","level","terrain","fixture","entities","poi","other"),"JFR target")
                events.append((a,b,e["event"],e["target"]))
    events.sort()
    index=0
    rows=[]
    for s in ticks:
        t=s["tick"]
        begin,end=spans[t]
        while index<len(events) and events[index][1]<=begin:
            index+=1
        intervals=[]
        others=[]
        target=[]
        gc=[]
        forces=[]
        unknown_forces=[]
        level_writes=[]
        i=index
        while i<len(events) and events[i][0]<end:
            a,b,name,kind=events[i]
            i+=1
            if b<=begin:
                continue
            span=max(a,begin),min(b,end)
            intervals.append(span)
            if name=="jdk.GCPhasePause":
                gc.append(span)
            elif kind=="fixture":
                target.append(span)
            else:
                others.append(span)
            if name=="jdk.FileForce":
                forces.append(span)
                if kind=="other":
                    unknown_forces.append(span)
            if name=="jdk.FileWrite" and kind=="level":
                level_writes.append(span)
        wall=s["end"]-s["begin"]
        covered=union_ns(intervals)
        require(covered<=end-begin,"event accounting")
        rows.append(dict(fork=f,tick=t,mode=s["mode"],arm=s["arm"],part=s["part"],
                         wall_ms=ms(wall),wait1_ms=ms(s["wait1"]),span_ms=ms(end-begin),
                         fixture_ms=ms(union_ns(target)),other_files_ms=ms(union_ns(others)),
                         all_forces_ms=ms(union_ns(forces)),gc_ms=ms(union_ns(gc)),
                         uncategorized_forces=len(unknown_forces),
                         uncategorized_force_ms=ms(union_ns(unknown_forces)),
                         longest_uncategorized_force_ms=ms(max((b-a for a,b in unknown_forces),default=0)),
                         level_write_ms=ms(union_ns(level_writes)),
                         union_ms=ms(covered),remaining_ms=ms(end-begin-covered),
                         max_file_ms=ms(max((b-a for a,b in target+others),default=0)),
                         checked_sync=int(t in sync)))
    return rows


def metrics(rows):
    out=describe(rows)
    if rows[0]["observer"]=="bare":
        # This control does not measure the storage path at all.
        out["save_ms"]=""
        return out
    def avg(k):
        return ms(fmean(s[k] for s in rows))
    def count(k):
        return sum(s[k].bit_count() for s in rows)
    out.update(wait1_ms=avg("wait1"),wait0_ms=avg("wait0"),force_ms=avg("forced"),
               after_ms=avg("after"),completed_ms=ms(fmean(s["end"]-s["begin"]+s["after"] for s in rows)),
               peak_qin=max(s["qin"] for s in rows),peak_qout=max(s["qout"] for s in rows),
               later=sum(s["after"]>0 for s in rows),written_B=round(fmean(s["bytes"] for s in rows),2),
               requests=count("requested"),done=count("done"),data=count("payload"),heads=count("header"),
               hits=count("hit"),overlap=count("overlap"),forces=sum(s["forces"] for s in rows))
    return out


def windows(ts):
    out=[]
    for (observer,f,m,a),block in groups([s for s in ts if s["tick"]>=100],["observer","fork","mode","arm"]):
        require([s["row"] for s in block]==list(range(25)),"window")
        out.append(dict(observer=observer,fork=f,mode=m,arm=a,start=block[1]["tick"],
                        window_ms=ms(sum(s["end"]-s["begin"] for s in block)),**metrics(block[1:13])))
    return out


def delta(x,y,k):
    return round(x[k]-y[k],6)


def comparisons(ws):
    pairs=[]
    for (observer,f,m),block in groups(ws,["observer","fork","mode"]):
        require([s["arm"] for s in block]==[0,1,2],"arms")
        for i,j in ((0,1),(0,2),(1,2)):
            x,y=block[i],block[j]
            pairs.append(dict(observer=observer,fork=f,mode=m,base=i,arm=j,
                    **{k:delta(x,y,k) for k in ("mean_ms","window_ms","p50_ms","p95_ms","alloc_B","cpu_ms")},
                    **{k:delta(x,y,k) if observer!="bare" else "" for k in ("wait1_ms","completed_ms")}))
    effects=[]
    for (obs,m,i,j),block in groups(pairs,["observer","mode","base","arm"]):
        d=[p["mean_ms"] for p in block]
        require(len(d)==(6 if obs=="jfr" else 3),"pair coverage")
        leave=[fmean(d[:k]+d[k+1:]) for k in range(len(d))]
        ref=fmean(s["mean_ms"] for s in ws if (s["observer"],s["mode"],s["arm"])==(obs,m,i))
        effects.append(dict(observer=obs,mode=m,base=i,arm=j,n=len(d),wins=sum(x>0 for x in d),
                   window_wins=sum(p["window_ms"]>0 for p in block),
                   p50_wins=sum(p["p50_ms"]>0 for p in block),
                   p95_wins=sum(p["p95_ms"]>0 for p in block),
                   mean_ms=round(fmean(d),6),saved_pct=round(100*fmean(d)/ref,2),
                   median_ms=round(median(d),6),min_ms=min(d),max_ms=max(d),
                   leave_min_ms=round(min(leave),6),leave_max_ms=round(max(leave),6),
                   window_ms=round(fmean(p["window_ms"] for p in block),6),
                   wait1_ms=round(fmean(p["wait1_ms"] for p in block),6) if obs!="bare" else ""))
    return pairs,effects

def observers(ws,pairs):
    """Match by scenario, input and exact position. Never pool the two JVM sets."""
    costs=[]
    for (f,m,a),block in groups([s for s in ws if s["fork"] in MATCH],["fork","mode","arm"]):
        require(len(block)==3 and len({s["start"] for s in block})==1,"observer positions")
        bare,light,jfr=({s["observer"]:s for s in block}[k] for k in OBS)
        costs.append(dict(fork=f,mode=m,arm=a,start=bare["start"],
                bare_ms=bare["mean_ms"],light_ms=light["mean_ms"],jfr_ms=jfr["mean_ms"],
                light_minus_bare_ms=delta(light,bare,"mean_ms"),jfr_minus_light_ms=delta(jfr,light,"mean_ms"),
                light_minus_bare_alloc_B=delta(light,bare,"alloc_B"),
                jfr_minus_light_alloc_B=delta(jfr,light,"alloc_B")))
    sensitivity=[]
    for (f,m,a),block in groups([p for p in pairs if p["fork"] in MATCH and p["base"]==0],
                                 ["fork","mode","arm"]):
        require(len(block)==3,"observer contrasts")
        values={s["observer"]:s["mean_ms"] for s in block}
        b,l,j=[values[k] for k in OBS]
        sensitivity.append(dict(fork=f,mode=m,arm=a,placebo_ms=b,light_ms=l,jfr_ms=j,
                    light_net_ms=round(l-b,6),jfr_net_ms=round(j-b,6),jfr_shift_ms=round(j-l,6)))
    return costs,sensitivity


def report(exp,out):
    root=exp/"runs"
    provenance(root)
    old.provenance(PARENT/"runs")
    all_ticks=[]
    files=[]
    events=[]
    for f,observer in host.PLAN:
        folder=root/f"{observer}-{f}"
        rows=clock(folder,f,observer)
        files.extend(images(folder,f,observer,rows))
        if observer=="jfr":
            events.extend(recording(folder,f,rows))
        all_ticks.extend(rows)
    summary=[dict(observer=k,mode=m,arm=a,part=p,**metrics(batch))
             for (k,m,a,p),batch in groups(all_ticks,["observer","mode","arm","part"])]
    ws=windows(all_ticks)
    pairs,effects=comparisons(ws)
    costs,sensitivity=observers(ws,pairs)
    tails=[dict(observer=s["observer"],fork=s["fork"],tick=s["tick"],mode=s["mode"],arm=s["arm"],
                part=s["part"],wall_ms=ms(s["end"]-s["begin"]),cpu_ms=ms(s["cpu"]),
                wait1_ms=ms(s["wait1"]) if s["observer"]!="bare" else "",
                save_ms=ms(s["saved"]-s["edited"]) if s["observer"]!="bare" else "")
           for s in all_ticks if s["end"]-s["begin"]>50_000_000]
    out.mkdir(exist_ok=True,parents=True)
    for name,batch in dict(summary=summary,windows=ws,pairs=pairs,effects=effects,costs=costs,
                           sensitivity=sensitivity,images=files,events=events,tails=tails).items():
        columns=list(dict.fromkeys(k for r in batch for k in r)) if batch else [
                "observer","fork","tick","mode","arm","part","wall_ms","cpu_ms","wait1_ms","save_ms"]
        save(out,name,batch,columns)
    worst=[max(batch,key=lambda r:r["wall_ms"]) for _,batch in groups(
        [r for r in events if r["part"]=="active" and r["mode"]>=0],["mode","arm"])]
    data=dict(worst=worst,rows=[r for r in summary if r["mode"]>=0 and r["part"]=="active"],
              pairs=[r for r in pairs if r["base"]==0],sensitivity=sensitivity)
    html=Path(__file__).with_name("observer44_view.html").read_text(encoding="utf8")
    (out/"observer.html").write_text(html.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                    encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report(args.experiment,args.output)
