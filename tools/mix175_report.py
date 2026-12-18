"""Pair the same game step, then separate process, switching and schedule effects."""
import json
from collections import defaultdict
from statistics import median

import mix175_runs as d
from sustain168_report import deep,tables,write,cli,check,prev
from mutate166_report import boundary


def arm(r):
    return chr(r["arm165"])


def clean(r):
    return not (r["saves"] or r["possible"] or r["encodes"])


def ordinary(r):
    return r["made"] and r["step"]%512 not in (0,504)


def costs(seq):
    return dict(**prev.stats(seq),dispatch_us=round(median(t["dispatch_ns"] for t in seq)/1e3,3),
                dispatch_ms=sum(t["dispatch_ns"] for t in seq)/1e6,
                wall_ms=sum(t["wall_ns"] for t in seq)/1e6,
                input_ms=sum(t["input_ns"] for t in seq)/1e6,
                check_ms=sum(t["check_ns"] for t in seq)/1e6,
                encode_ms=sum(t["encode_ns"] for t in seq)/1e6)


def aligned(data,pairs):
    check(len(pairs)==2 and all(len(v)==12160 for v in pairs),"two streams")
    groups=defaultdict(list)
    for x,y in zip(*pairs):
        check(arm(x)!=arm(y) and all(x[key]==y[key] for key in ("step","order","made","added")),"alignment")
        pair=(x,y) if arm(x)=="P" else (y,x)
        for subset in ("all","matched"):
            if subset=="matched" and not (clean(x) and clean(y)): continue
            groups["full",subset].append(pair)
            if x["made"]:
                typ={0:"refill",504:"last"}.get(x["step"]%512,"ordinary")
                groups[typ,subset].append(pair)
    for (typ,subset),sample in groups.items():
        for i,key in enumerate("PC"):
            seq=[pair[i] for pair in sample]
            data["paired"].append(dict(kind=typ,subset=subset,arm=key,**costs(seq),
                wins=sum(pair[i]["wall_ns"]<pair[1-i]["wall_ns"] for pair in sample)))
    check(len(groups["ordinary","all"])==1473 and len(groups["refill","all"])==23 and
          len(groups["last","all"])==24,"complete sets")


def detail(data,j,c,rows,seq,enc,pauses):
    check(arm(rows[0])==j[-1] and sum(t["made"] for t in rows)==94371840 and
          rows[-1]["issued"]==rows[-1]["completed"],"complete")
    deep.detail(data,j,c,rows,seq,enc,pauses)
    data["terminal"].extend(boundary(j,r) for r in rows[-9:])
    plan=d.schedule(j[-1])
    changes=defaultdict(list)
    for i,key in enumerate(plan):
        part=[r for r in seq if r["step"]//512==i]
        matched=[r for r in part if ordinary(r) and clean(r)]
        before=plan[i-1] if i else "-"
        data["by_stack"].append(dict(job=j,stack=i,previous=before,arm=key,
            clean_ticks=len(matched),clean_dispatch_us=median(r["dispatch_ns"] for r in matched)/1000,
            clean_wall_us=median(r["wall_ns"] for r in matched)/1000,**costs(part)))
        if i:
            t=part[0]
            check(t["step"]==i*512,"missing refill")
            data["refill"].append(dict(previous=before,arm=key,**boundary(j,t)))
            changes[before+key].append(t)
    for change,sample in changes.items():
        data["switches"].append(dict(job=j,path=change,drained=sum(t["drained"] for t in sample),
            cleared=sum(t["cleared"] for t in sample),**costs(sample)))
    for label,span in (("all",seq),("early",seq[:6080]),("late",seq[6080:])):
        for key in "PC":
            part=[r for r in span if arm(r)==key]
            for partname,scope in (("full",part),("clean_delivery",[r for r in part if ordinary(r) and clean(r)])):
                data["within"].append(dict(job=j,arm=key,part=label,scope=partname,**costs(scope)))


def report(root,out):
    pairs=[]
    def observe(data,j,c,rows,seq,enc,pauses):
        detail(data,j,c,rows,seq,enc,pauses)
        pairs.append(seq)
    data=tables(root,d,observe,False)
    aligned(data,pairs)
    path=root/"final"
    meta=json.loads((root/"runs/manifest.json").read_text())
    slots=deep.depth.previous.d.SLOTS
    check(set(meta["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in slots} and
          d.lab.manifest(path)==meta["final"],"final inputs")
    for job in d.JOBS:
        for i in slots:
            data["final"].append(dict(job=job,**deep.depth.previous.disk((path/f"{job}-{i}.bin").read_bytes(),i)))
    write(data,out)


if __name__=="__main__":
    cli(report)
