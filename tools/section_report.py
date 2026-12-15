"""Recompute local ChunkSerializer comparisons and real save records, without starting Minecraft."""
import argparse
import csv
import gzip
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median

import deadlines as lab
import layout
import sections
import save_report as prev
from deadline_report import require, stats, write, FIELDS, METRICS

MODES = ("RAW","DIRECT","COPY","POOL","REUSE")
COUNTS = (1,3,12)
ORDERS = ((1,3,12),(12,1,3),(3,12,1))
CASES = ("flat","mixed")
MEASURES = ("inside","snapshot","submit","wait","main_cpu","worker_cpu","main_alloc","worker_alloc","uniform","hits")
LOCAL = ("samples","mean","p50","p95","p99","max","over50_fraction","heap_max",*MEASURES)


def read(path):
    with path.open(newline="") as stream:
        return [{k: v if k=="mode" else int(v) for k,v in r.items()} for r in csv.DictReader(stream)]


def check_local(rows, f, groups):
    expected = [(i,n,r,s) for i in (0,1) for n in COUNTS for r in range(-10,40) for s in range(5)]
    hashes = {}
    for row, (fixture,n,r,slot) in zip(rows,expected,strict=True):
        mode = MODES[(r+slot+f)%5]
        require((row["fixture"],row["n"],row["round"],row["slot"],row["mode"]) ==
                (fixture,n,r,slot,mode),row)
        require(row["states"]==row["biomes"]==24*n and row["wall"]>=row["inside"]>=
                row["snapshot"]+row["submit"]+row["wait"]>=0,row)
        require(all(row[k]>=0 for k in MEASURES) and 0<=row["hits"]<=row["uniform"]<=48*n,row)
        require(hashes.setdefault((fixture,n),row["hash"])==row["hash"],row)
        if mode!="REUSE":
            require(row["uniform"]==row["hits"]==0,row)
        if mode!="POOL":
            require(row["submit"]==row["wait"]==0,row)
        if mode not in ("POOL","COPY"):
            require(row["snapshot"]==0,row)
        if mode=="RAW":
            require(row["inside"]==0,row)
        if r>=0:
            groups[CASES[fixture],n,mode].append(row)


def local_stats(rows):
    times=sorted(r["wall"] for r in rows)
    n=len(times)
    return [n,round(fmean(times),2),*(times[math.ceil(n*q/100)-1] for q in (50,95,99,100)),
            round(sum(t>50_000_000 for t in times)/n,7),max(r["heap"] for r in rows),
            *(round(fmean(r[k] for r in rows),2) for k in MEASURES)]


def check_live(path, f, mode, ref, meta):
    raw = gzip.decompress((path/"server.csv.gz").read_bytes())
    lab.validate(raw,f,ref)
    ticks = {}
    for r in csv.DictReader(io.StringIO(raw.decode())):
        t=int(r["server_tick"])
        data=tuple(int(r[k]) for k in FIELDS)
        require(min(data)>=0 and data[-2:]==(0,0) and r["event"]=="1",r)
        ticks[t]=data
    require(min(ticks)==60 and len(ticks)==59640, "replay length")
    events=read(path/"events.csv")
    writes=read(path/"writes.csv")
    calls=read(path/"sections.csv")
    require(len(writes)==len(calls)==16 and meta["checked_barrels"]==36 and
            meta["reload_game_time"]==events[-1]["game_time"],"incomplete reload")
    require(len({e["game_time"]-e["tick"] for e in events})==1,"level time")
    for c in calls:
        require(c["mode"]==mode and c["states"]==c["biomes"]==24 and
                0<=c["hits"]<=c["uniform"]<=48 and c["wall"]>=c["inside"]>=0,c)
    require([(c["tick"],c["x"],c["z"]) for c in calls]==
            [(w["tick"],w["x"],w["z"]) for w in writes],"submission order")
    observed=[]
    for t,n,e in zip(prev.TICKS,(-1,0,*ORDERS[f],0),events,strict=True):
        tick=dict(zip(FIELDS,ticks[t],strict=True))
        work=[w for w in writes if w["tick"]==t]
        io_data=prev.check_event(e,work,t,n,tick)
        inside=[c for c in calls if c["tick"]==t]
        observed.append(dict(fork=f,mode=mode,**e,**{k:tick[k] for k in prev.EXTRA},
                             **dict(zip(prev.IO,io_data,strict=True)),
                             **{k:sum(c[k] for c in inside) for k in ("inside","states","biomes","uniform","hits")}))
    fingerprints = [(c["tick"],c["x"],c["z"],c["hash"]) for c in calls]
    return observed, fingerprints, stats(list(ticks.values()))


def report(folder,out):
    meta=json.loads((folder/"manifest.json").read_text())
    previous=json.loads(sections.PREV.read_text())
    require(meta["sources"]==sections.sources() and meta["java"]==previous["java"]
            and meta["properties"]==lab.PROPS and meta["flags"]==lab.FLAGS
            and meta["order"]==[list(pair) for pair in sections.ORDER],"provenance")
    names = [f"{f}-{m}/{name}" for f,m in sections.ORDER for name in
             ("events.csv","writes.csv","server.csv.gz","local.csv","sections.csv")]
    prev.verify_files(folder,names,meta)
    ref=lab.reference(gzip.decompress(layout.REF.read_bytes()))
    events, hosts, local, pairs = [], [], [], []
    pooled=defaultdict(list)
    fingerprints={}
    for f, live in sections.ORDER:
        key=f"{f}-{live}"
        path=folder/key
        data, hashes, host = check_live(path,f,live,ref,meta["checks"][key])
        require(fingerprints.setdefault(f,hashes)==hashes, ("submitted order or NBT hash differs",f))
        events.extend(data)
        hosts.append([f,live,*host])
        groups=defaultdict(list)
        check_local(read(path/"local.csv"),f,groups)
        for fixture in CASES:
            for n in COUNTS:
                for mode in MODES:
                    group=groups[fixture,n,mode]
                    require(len(group)==40,(key,fixture,n,mode))
                    pooled[fixture,n,mode].extend(group)
                    local.append([key,fixture,n,mode,*local_stats(group)])
                for a,b in (("RAW","DIRECT"),("RAW","REUSE"),("RAW","POOL"),
                            ("DIRECT","COPY"),("COPY","POOL"),("DIRECT","REUSE")):
                    x,y = (groups[fixture,n,path] for path in (a,b))
                    relative = [q["wall"]/p["wall"] for p,q in zip(x,y,strict=True)]
                    pairs.append([key,fixture,n,a,b,round(median(relative),5),
                                  median(q["wall"]-p["wall"] for p,q in zip(x,y,strict=True)),
                                  sum(t<1 for t in relative)])
    fields=["fixture","chunks","mode",*LOCAL]
    overview = [[*k,*local_stats(v)] for k,v in sorted(pooled.items())]
    out.mkdir(exist_ok=True,parents=True)
    write(out,"local.csv",fields,overview)
    write(out,"processes.csv",["process",*fields],local)
    write(out,"pairs.csv",["process","fixture","chunks","base","candidate","median_ratio",
                           "median_delta_ns","wins_of_40"],pairs)
    write(out,"host.csv",["fork","mode",*METRICS],hosts)
    write(out,"saves.csv",events[0].keys(),[e.values() for e in events])
    template = Path(__file__).with_name("section_view.html").read_text(encoding="utf8")
    payload = dict(local=[dict(zip(fields,r,strict=True)) for r in overview],saves=events)
    (out/"sections.html").write_text(template.replace("__DATA__",json.dumps(payload,separators=(",",":"))),
                                     encoding="utf8",newline="\n")
    print("Verified 357840 host ticks, 96 chunk submissions, 6 reloads and 9000 local batches")
    for case in CASES:
        for n in COUNTS:
            print(case,n,"p50 us",{r[2]:r[5]/1000 for r in overview if r[:2]==[case,n]})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.results,args.output or args.results.parent)
