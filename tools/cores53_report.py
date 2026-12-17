"""Compare two CPU masks within each JVM. Cycles are reported in their own units."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean

import cores53_runs as c
import history50_report as old
from cores53_runs import check,lab


def measurements(path):
    with gzip.open(path,"rt",encoding="utf8") as f:
        return [{k:v if k=="mode" else int(v) for k,v in t.items()} for t in csv.DictReader(f)]


def join(job,rows,detail,meta):
    masks=dict(meta["masks"],U=meta["original"][job])
    check(all(m & masks["U"]==m for m in masks.values()),"original affinity")
    for t,d,mode in zip(rows,detail,c.schedule(job),strict=True):
        check(d["tick"]==t["tick"] and d["mode"]==mode,"timeline")
        check(d["cycles"]>=0,"cycles")
        for name in ("first","last"):
            n=d[name]
            check(0<=n<63 and masks[mode]&(1<<n),"cpu mask")
        def kind(n):
            return next((k for k in "HL" if masks[k]&(1<<n)),"X")
        yield dict(t,**d,first_group=kind(d["first"]),last_group=kind(d["last"]))


def read(root):
    files=[job+s for job in c.JOBS for s in (".csv.gz","-cpu.csv.gz")]
    meta=old.previous.manifest(root,files)
    check(meta["jobs"]==c.JOBS and meta["sources"]==c.sources() and meta["flags"]==lab.FLAGS
          and meta["properties"]==lab.PROPS and
          meta["generated"]==hashlib.sha256(c.transform().encode()).hexdigest(),"driver")
    ref=json.loads(c.base.OLD.read_text())
    check(meta["java"].split()==ref["java"].split() and all(meta["jars"][k]==ref["jars"][k] for k in "AB")
          and meta["jars"]["time"]!=ref["jars"]["time"],"build")
    check(meta["patterns"]==list(map(list,c.ORDERS)) and meta["masks"]==c.masks(meta["cpus"]),"topology")
    check(meta["plans"]=={k:list(map(list,c.base.plan(k))) for k in c.base.ORDERS[0]},"plans")
    data={}
    for job in c.JOBS:
        rows=c.host.records(root/(job+".csv.gz"))
        c.base.validate(rows,job)
        data[job]=list(join(job,rows,measurements(root/(job+"-cpu.csv.gz")),meta))
    return data


def summary(rows):
    return dict(**old.stats(rows),cycles=round(mean(t["cycles"] for t in rows),1),
                cpu_changes=sum(t["first"]!=t["last"] for t in rows),
                group_changes=sum(t["first_group"]!=t["last_group"] for t in rows),
                **{k+"_starts":sum(t["first_group"]==k for t in rows) for k in "HLX"})


def segments(data):
    per=[]
    windows=[]
    local=[]
    process=[]
    for job,rows in data.items():
        for phase in old.STAGES:
            sample=old.slice_rows(rows,phase)
            bands={}
            for mode in "UHL":
                subset=[t for t in sample if t["mode"]==mode]
                check(len(subset)==32 and sum(t["made"] for t in subset)==256,"band size")
                s=bands[mode]=summary(subset)
                per.append(dict(job=job,phase=phase,mode=mode,**s))
            h,l=bands["H"],bands["L"]
            local.append(dict(job=job,phase=phase,**{f"{m}_us":b["mean_us"] for m,b in bands.items()},
                              **{f"L_H_{k}":round(l[k]-h[k],3)
                              for k in ("mean_us","p50_us","p95_us","blocks_us","other_us","alloc_B","cycles")}))
            for i in range(0,96,16):
                window=sample[i:i+16]
                check(len(set(t["mode"] for t in window))==1,"window")
                windows.append(dict(job=job,phase=phase,mode=window[0]["mode"],first_tick=window[0]["tick"],
                               **summary(window)))
        for mode in "UHL":
            part=[t for t in rows if t["phase"] in old.STAGES and t["t"]>=0 and t["mode"]==mode]
            process.append(dict(job=job,mode=mode,**summary(part)))
    return per,windows,local,process


def totals(data):
    for version in "AB":
        for mode in "UHL":
            part=[t for job,rows in data.items() if job[-2]==version for t in rows
                  if t["phase"] in old.STAGES and t["t"]>=0 and t["mode"]==mode]
            check(len(part)==192 and sum(t["made"] for t in part)==1536,"total")
            yield dict(version=version,mode=mode,**summary(part))


def destinations(data):
    for job,rows in data.items():
        counts=Counter((t["phase"],int(t["t"]>=0),t["mode"],t["first"],t["last"]) for t in rows)
        for (phase,formal,mode,first,last),n in sorted(counts.items()):
            yield dict(job=job,phase=phase,formal=formal,mode=mode,first=first,last=last,ticks=n)


def report(root,out):
    data=read(root/"runs")
    per,windows,local,process=segments(data)
    passages,_=old.process(data)
    tables=dict(summary=totals(data),runs=process,stages=per,windows=windows,pairs=local,
                cores=destinations(data),audit=old.audit(data),passages=passages)
    out.mkdir(parents=True,exist_ok=True)
    for name,table in tables.items():
        old.previous.write(out,name,list(table))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
