"""Validate the no-injection placebo and switch runs from raw host and CPU clocks."""
import argparse
import json
from pathlib import Path
from statistics import mean

from cores53_report import measurements
import guard49_report as old
import scan55_runs as s
from scan55_runs import check,lab,h

PHASES=("idle","sparse","feed0","feed26")


def provenance(folder,jobs,files,generated,plans,modes):
    meta=old.manifest(folder,[j+suffix for j in jobs for suffix in (".csv.gz","-cpu.csv.gz")])
    ref=json.loads(s.base.OLD.read_text())
    check(meta["jobs"]==jobs and meta["sources"]==files and meta["flags"]==lab.FLAGS
          and meta["properties"]==lab.PROPS and meta["generated"]==generated,"driver")
    check(meta["java"].split()==ref["java"].split() and meta["jars"]["A"]==ref["jars"]["A"]
          and set(meta["jars"])==set("A"+modes) and len(set(meta["jars"].values()))==1+len(modes),"build")
    check(meta["masks"]==s.cpu.masks(meta["cpus"]) and set(meta["original"])==set(jobs),"topology")
    check(meta["plans"]=={j:list(map(list,plans(j))) for j in jobs},"plans")
    return meta


def join(job,rows,detail,meta,labels,modes):
    masks=dict(meta["masks"],U=meta["original"][job])
    check(all(m & masks["U"]==m for m in masks.values()),"original mask")
    for t,d,gate,mode in zip(rows,detail,labels,modes,strict=True):
        check(d["tick"]==t["tick"] and d["mode"]==mode and d["gate"]==int(gate),"timeline")
        check(d["cycles"]>=0 and set(d)=={"tick","mode","gate","first","last","cycles"},"cycles")
        for k in ("first","last"):
            check(0<=d[k]<63 and masks[mode]&(1<<d[k]),"core")
        yield dict(t,**d)


def read(root):
    s.contract.verify(root/"contract")
    folder=root/"runs"
    meta=provenance(folder,s.JOBS,s.sources(),s.hashes(),s.plan,"PX")
    check(meta["contract"]==lab.digest(root/"contract/manifest.json") and
          meta["labels"]=={j:s.pattern(j) for j in s.JOBS},"reference")
    data={}
    for j in s.JOBS:
        labels=s.script(j)
        raw=h.host.records(folder/(j+".csv.gz"))
        cpu=measurements(folder/(j+"-cpu.csv.gz"))
        data[j]=list(join(j,h.annotated(raw,s.plan(j)),cpu,meta,labels,"H"*len(labels)))
    return data


def stats(rows):
    m=old.summary(rows)
    del m["pending_end"],m["qlast_max"]
    return dict(**m,cycles=round(old.avg(rows,"cycles"),1),cpu_changes=sum(t["first"]!=t["last"] for t in rows))


def chronology(rows):
    debt=peak=0
    for t in rows:
        debt=max(0,debt+t["wall_ns"]-50_000_000)
        peak=max(peak,debt)
    return dict(**stats(rows),end_pending=rows[-1]["pending"],end_q=rows[-1]["qout"],
                debt_peak_us=old.micro(peak),debt_end_us=old.micro(debt),
                span_us=old.micro((rows[-1]["begin_ns"]+rows[-1]["wall_ns"]-rows[0]["begin_ns"])/len(rows)))


def decision(p,x):
    check(len(x)==len(p)==4,"pair count")
    wins=sum(v>0 for v in x)
    band=max(map(abs,p))
    return dict(wins=wins,mean_D_us=round(mean(x),3),min_D_us=min(x),max_D_us=max(x),
                placebo_mean_us=round(mean(p),3),placebo_abs_max_us=band,
                signal=int(wins>=3 and mean(x)>band))


def split(data):
    per,pairs,summary,verdict,pulses,audit=[],[],[],[],[],[]
    for j,rows in data.items():
        check(sum(t["made"] for t in rows)==83456,"all deliveries")
        audit.append(dict(job=j,part="all",**chronology(rows)))
        for t in rows:
            if t["t"]==128:
                audit.append(dict(job=j,part=t["phase"]+"_drain",**chronology([t])))
    for phase in PHASES:
        diff={"P":[],"X":[]}
        for mode in diff:
            parts=[[],[]]
            for j,rows in data.items():
                if j[-1]!=mode:
                    continue
                group=[]
                for gate in range(2):
                    part=[t for t in rows if t["phase"]==phase and t["gate"]==gate and 0<=t["t"]<128]
                    info=stats(part)
                    check(len(part)==64 and info["made"]==dict(idle=0,sparse=512,feed0=16384,feed26=16384)[phase]
                          and info["added"]==(16384 if phase.startswith("feed") else 0),"balance")
                    per.append(dict(job=j,phase=phase,gate=gate,**info))
                    parts[gate].extend(part)
                    group.append(info)
                a,b=group
                delta={k:round(a[k]-b[k],3) for k in ("mean_us","p50_us","p95_us","p99_us","blocks_us",
                                                        "other_us","cpu_us","alloc_B","cycles")}
                diff[mode].append(delta["mean_us"])
                pairs.append(dict(job=j,phase=phase,off_us=a["mean_us"],on_us=b["mean_us"],**delta))
            for gate,part in enumerate(parts):
                summary.append(dict(arm=mode+str(gate),phase=phase,**stats(part)))
                if phase.startswith("feed"):
                    for offset in (0,8,-1):
                        sub=[t for t in part if (t["t"]%16 if t["t"]%8==0 else -1)==offset]
                        pulses.append(dict(arm=mode+str(gate),phase=phase,offset=offset,**stats(sub)))
        verdict.append(dict(phase=phase,**decision(diff["P"],diff["X"])))
    return dict(stages=per,pairs=pairs,summary=summary,verdict=verdict,pulses=pulses,audit=audit)


def report(root,out):
    tables=split(read(root))
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        old.write(out,name,rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
