"""Compute independent JVM deployment effects and preserve every drain and warmup."""
import argparse
import json
from pathlib import Path
from statistics import mean

import deploy58_runs as d
from deploy58_runs import check,h,lab
import guard49_report as old

PHASES=("idle","sparse","feed0","feed26","used")


def verify(folder,jobs,files,hashes,plans,arms):
    meta=old.manifest(folder,[j+".csv.gz" for j in jobs])
    ref=json.loads(d.base.OLD.read_text())
    check(meta["jobs"]==jobs and meta["sources"]==files and meta["flags"]==lab.FLAGS and
          meta["properties"]==lab.PROPS and meta["generated"]==hashes,"measurement code")
    check(meta["java"].split()==ref["java"].split() and meta["jars"]["A"]==ref["jars"]["A"]
          and set(meta["jars"])==set("A"+arms) and len(set(meta["jars"].values()))==len(arms)+1,"jars")
    check(meta["plans"]=={j:list(map(list,plans(j))) for j in jobs},"inputs")
    return meta


def read(root):
    path=root/"runs"
    verify(path,d.JOBS,d.sources(),d.hashes(),d.plan,"PSI")
    return {j:list(h.annotated(h.host.records(path/(j+".csv.gz")),d.plan(j))) for j in d.JOBS}


def stats(rows):
    info=old.summary(rows)
    del info["qlast_max"],info["pending_end"]
    return info


def chronological(rows):
    debt=peak=0
    for t in rows:
        debt=max(0,debt+t["wall_ns"]-50_000_000)
        peak=max(peak,debt)
    return dict(**stats(rows),debt_peak_us=old.micro(peak),debt_end_us=old.micro(debt),
        end_queue=rows[-1]["qout"],end_pending=rows[-1]["pending"],
        span_us=old.micro((rows[-1]["begin_ns"]+rows[-1]["wall_ns"]-rows[0]["begin_ns"])/len(rows)))


def evaluate(groups):
    pairs=[]
    signals=[]
    for phase in PHASES:
        for arm in ("S","I"):
            sub=[]
            for g in range(3):
                a,b=(groups[phase,k,g] for k in ("P",arm))
                delta={key:round(a[key]-b[key],3) for key in
                       ("mean_us","p50_us","p95_us","p99_us","blocks_us","other_us","cpu_us","alloc_B")}
                pairs.append(dict(phase=phase,arm=arm,group=g,baseline_us=a["mean_us"],candidate_us=b["mean_us"],**delta))
                sub.append(delta["mean_us"])
            x,y=(groups[phase,k,"all"] for k in ("P",arm))
            signals.append(dict(phase=phase,arm=arm,wins=sum(v>0 for v in sub),
                    mean_gain_us=round(mean(sub),3),gain_pct=round(100*mean(sub)/x["mean_us"],2),
                    min_us=min(sub),max_us=max(sub),p99_gain_us=round(x["p99_us"]-y["p99_us"],3),
                    pass_stage=int(min(sub)>0 and x["p99_us"]>=y["p99_us"])))
    return pairs,signals


def tables(data):
    groups={}
    summary,process,pulses,audit=[],[],[],[]
    for job,rows in data.items():
        check(sum(t["made"] for t in rows)==66816,"output")
        audit.append(dict(job=job,part="all",**chronological(rows)))
        for t in rows:
            if t["t"]==96:
                audit.append(dict(job=job,part=t["phase"]+"_drain",**chronological([t])))
    for phase in PHASES:
        for arm in "PSI":
            combined=[]
            for j,rows in data.items():
                if j[-1]!=arm:
                    continue
                part=[t for t in rows if t["phase"]==phase and 0<=t["t"]<96]
                info=chronological(part)
                check(len(part)==96 and info["made"]==dict(idle=0,sparse=768,feed0=24576,feed26=24576,used=0)[phase]
                      and info["added"]==(24576 if phase.startswith("feed") else 0),"balance")
                groups[phase,arm,int(j[0])]=info
                process.append(dict(job=j,phase=phase,**info))
                combined.extend(part)
            info=groups[phase,arm,"all"]=stats(combined)
            summary.append(dict(phase=phase,arm=arm,**info))
            if phase.startswith("feed"):
                for offset in (0,8,-1):
                    part=[t for t in combined if (t["step"]%16 if t["step"]%8==0 else -1)==offset]
                    pulses.append(dict(phase=phase,arm=arm,offset=offset,**stats(part)))
    pairs,signals=evaluate(groups)
    return dict(summary=summary,pairs=pairs,verdict=signals,process=process,pulses=pulses,audit=audit)


def report(root,out):
    results=tables(read(root))
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in results.items():
        old.write(out,name,rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
