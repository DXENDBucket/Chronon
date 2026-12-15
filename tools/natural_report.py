"""Recheck experiment 18 clocks, exposure to unfinished writes and workload equivalence."""
import argparse
import csv
import json
import math
import re
import tempfile
from collections import defaultdict
from pathlib import Path
from statistics import median, fmean

from deadline_report import require, write
import natural_saves as ns
import fixed_saves as fixed

MODES=("RAW","REUSE","EXACT")
GROUPS=("fresh","reload","fixed")
STATS=("mean","p50","p95","p99","max","over50_fraction","cpu","alloc","heap_max")
POS={(x,z) for x in range(208,216) for z in range(208,212)}


def read(folder,name):
    with (folder/name).open(newline="") as stream:
        return [{k:v if k in ("mode","full","palettes") else int(v) for k,v in row.items()}
                for row in csv.DictReader(stream)]


def manifest(folder,control):
    m=json.loads((folder/"manifest.json").read_text())
    require(m["sources"]==(fixed.sources() if control else ns.sources()),"source drift")
    require(m["java"]==json.loads(ns.t.PREV.read_text())["java"] and m["flags"]==ns.lab.FLAGS and
            m["properties"]==ns.t.PROPS and m["order"]==ns.ORDER,"settings")
    require(m["verified"]==([0,1] if control else [True]*6),"inventory verification")
    prefixes=[str(f) for f in range(6)] if control else [f"{f}-{s}" for f in range(6) for s in range(2)]
    files=[f"{d}/{name}.csv" for d in prefixes for name in ("writes","local","tick")]
    require(m["files"]=={n:ns.lab.digest(folder/n) for n in files},"raw files")
    return m


def stats(rows):
    times=sorted(r["wall"] for r in rows)
    n=len(times)
    return [round(fmean(times),2),*(times[math.ceil(n*q/100)-1] for q in (50,95,99,100)),
            round(sum(t>50_000_000 for t in times)/n,7),
            *(round(fmean(r[k] for r in rows),2) for k in ("cpu","alloc")),max(r["heap"] for r in rows)]


def local(rows,f,mode,tick):
    groups=defaultdict(list)
    counts={}
    for r,(rnd,slot) in zip(rows,((n,j) for n in range(-6,12) for j in range(3)),strict=True):
        m=MODES[(rnd+slot+f)%3]
        require((r["round"],r["slot"],r["mode"])==(rnd,slot,m),r)
        c=(r["blocks"],r["biomes"],r["scans"])
        require(r["calls"]==1536 and counts.setdefault(m,c)==c and
                all(0<=n<=768 for n in c) and r["wall"]>0 and min(r["cpu"],r["alloc"],r["heap"])>=0,r)
        if rnd>=0:
            groups[m].append(r)
    require(counts["RAW"]==(0,0,0) and counts["REUSE"][2]==0 and
            counts["REUSE"][0]==counts["EXACT"][0] and
            0<=counts["EXACT"][1]-counts["REUSE"][1]<=counts["EXACT"][2],counts)
    require(counts[mode][:2]==(tick["blocks"],tick["biomes"]),tick)
    return groups


def io_stats(t,writes):
    require(t["tick"]==63 and t["dirty"]==32 and t["blocked"]==0 and t["calls"]==1536,t)
    require(min(t.values())>=0 and t["wall"]>=t["save"]+t["return_gap"] and
            t["save"]>=t["levels"]+t["metadata"]+t["players"] and t["levels"]>=t["maps"]>=t["serialize"] and
            t["metadata"]>=t["file"]>=t["compress"]+t["replace"],t)
    require(len(writes)==32 and {(w["x"],w["z"]) for w in writes}==POS,"unexpected workload")
    timeline=[]
    for w in writes:
        require(0<=w["request"]<=w["submit"]<=t["save"] and
                w["request"]<=w["enter"]<=w["leave"]<=w["done"] and w["submit"]<=w["done"],w)
        require(w["light_changed"] in (0,1) and all(re.fullmatch("[a-f0-9]{64}",w[k]) for k in ("full","palettes")),w)
        timeline.extend([(w["request"],1),(w["done"],-1)])
    peak=pending=0
    for _,change in sorted(timeline):
        pending+=change
        peak=max(peak,pending)
    last=max(w["done"] for w in writes)
    stop=t["save"]+t["return_gap"]
    return dict(peak=peak,unfinished_at_save=sum(w["done"]>t["save"] for w in writes),
                unfinished_at_tick=sum(w["done"]>stop for w in writes),
                after_tick=max(0,last-stop),through_completion=t["wall"]+max(0,last-stop),
                worker=sum(w["leave"]-w["enter"] for w in writes),
                light_changed=sum(w["light_changed"] for w in writes))


def compare(a,b):
    ratios=[y["wall"]/x["wall"] for x,y in zip(a,b,strict=True)]
    return [len(a),round(median(ratios),6),median(y["wall"]-x["wall"] for x,y in zip(a,b)),
            sum(r<1 for r in ratios)]


def changes(a,b,key):
    other={(r["x"],r["z"]):r[key] for r in b}
    return sum(r[key]!=other[r["x"],r["z"]] for r in a)


def report(root,out):
    base=manifest(root/"cycles",False)
    other=manifest(root/"fixed",True)
    require(base["classes"]==other["classes"] and base["base"]==other["base"],"probe changed")
    with tempfile.TemporaryDirectory() as tmp:
        fixed.restore(Path(tmp))
    ticks,means,locals_,pairs,match=[],[],[],[],[]
    logs={}
    for g,phase in enumerate(GROUPS):
        pooled=defaultdict(list)
        host=defaultdict(list)
        for f,mode in enumerate(ns.ORDER):
            folder=root/"fixed"/str(f) if g==2 else root/"cycles"/f"{f}-{g}"
            t,=read(folder,"tick.csv")
            require(t["game"]==(63,125,126)[g],t)
            io=read(folder,"writes.csv")
            logs[phase,f]=io
            row=dict(phase=phase,fork=f,mode=mode,**t,**io_stats(t,io))
            ticks.append(row)
            host[mode].append(row)
            grouped=local(read(folder,"local.csv"),f+(6 if g==2 else 0),mode,t)
            for m,rows in grouped.items():
                pooled[m].extend(rows)
            for label,groups in [(f,grouped),*([("all",pooled)] if f==5 else [])]:
                for m,rows in groups.items():
                    locals_.append([phase,label,m,len(rows),*stats(rows),
                                    *(round(fmean(r[k] for r in rows),2) for k in ("blocks","biomes","scans"))])
                for a,b in (("RAW","REUSE"),("REUSE","EXACT"),("RAW","EXACT")):
                    pairs.append([phase,label,a,b,*compare(groups[a],groups[b])])
        for m,rows in host.items():
            means.append([phase,m,len(rows),*stats(rows)])
        for f in range(0,6,2):
            raw,reuse=sorted([f,f+1],key=lambda n:ns.ORDER[n])
            a,b=logs[phase,raw],logs[phase,reuse]
            ordered=all((x["x"],x["z"])==(y["x"],y["z"]) for x,y in zip(a,b))
            palettes,full=changes(a,b,"palettes"),changes(a,b,"full")
            match.append([phase,raw,reuse,int(ordered),palettes,full,int(ordered and not full)])
    for f in range(6):
        a,b=logs["fresh",f],logs["reload",f]
        match.append(["across_load",f,f,int([(w["x"],w["z"]) for w in a]==[(w["x"],w["z"]) for w in b]),
                      changes(a,b,"palettes"),changes(a,b,"full"),0])
    out.mkdir(parents=True,exist_ok=True)
    write(out,"ticks.csv",ticks[0].keys(),[r.values() for r in ticks])
    write(out,"host.csv",["phase","mode","samples",*STATS],means)
    write(out,"local.csv",["phase","fork","mode","samples",*STATS,"blocks","biomes","scans"],locals_)
    write(out,"pairs.csv",["phase","fork","base","candidate","samples","median_ratio","median_delta_ns","wins"],pairs)
    write(out,"matches.csv",["phase","first","second","same_order","different_palettes","different_full","matched"],match)
    template=Path(__file__).with_name("natural_view.html").read_text(encoding="utf8")
    payload=dict(ticks=ticks,match=match,local=[r for r in locals_ if r[1]=="all"])
    (out/"saves.html").write_text(template.replace("__DATA__",json.dumps(payload,separators=(",",":"))),
                                   encoding="utf8",newline="\n")
    print("Verified 18 save ticks, 576 writes, 972 replay batches and 14 checkpoint boots")
    for row in match[:9]:
        print(*row)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.runs,args.output or args.runs.parent)
