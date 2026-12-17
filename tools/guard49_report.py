"""Reconstruct Stone Line behavior, paired host costs and diagnostic controls offline."""
import argparse
import csv
import functools
import json
import math
from pathlib import Path
import statistics as stats

import guard49_runs as host
from guard49_contract import OLD, EXP, lab, r, check

PHASES=[p[0] for p in host.STAGES]


def manifest(path,names):
    data=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    check(set(data["files"])==set(names) and all(lab.digest(path/f)==v for f,v in data["files"].items()),
          f"raw files {path.name}")
    return data


def contract(root):
    r.provenance(OLD)
    frozen=json.loads((OLD/"manifest.json").read_text())
    wanted=r.model(r.commands())
    path=root/"contract"
    meta=manifest(path,["continuous.csv","seed.csv","own.csv","resumed.csv","own.zip"])
    jars=meta["jars"]
    check(jars["A"]==frozen["jars"]["reference"] and jars["probe"]==frozen["jars"]["probe"]
          and jars["A"]!=jars["B"],"candidate jars")
    for name,lo,hi in [("continuous",1,64),("seed",1,36),("own",37,64),("resumed",37,64)]:
        actual=r.trace(path/(name+".csv"))
        r.exact(name,r.select(wanted,lo,hi),actual)
        baseline="resumed" if name=="own" else name
        check(meta["files"][name+".csv"]==frozen["files"][baseline+".csv"],"reference trace")
    check(r.checkpoint(path/"own.zip")==r.checkpoint(OLD/"checkpoint.zip"),"candidate checkpoint")
    path=root/"observe"
    other=manifest(path,["A.csv","B.csv"])
    check(other["driver"]==lab.digest(EXP/"Observe49.java") and other["jars"]=={k:jars[k] for k in "AB"},"observer")
    return other["jars"],observations({k:r.table(path/(k+".csv")) for k in "AB"})


def observations(raw):
    merged=[]
    for t in range(1,11):
        for station in range(3):
            start=[2,1,2][station]
            elapsed=max(0,t-start+1)
            have=int(t>=start or station==2)
            made=int(elapsed>=8)
            expected=dict(tick=t,station=station,hopper=0,input=have-made,work=elapsed if not made else 0,output=made)
            merged.append(dict(**expected))
            for mode in "AB":
                calls=0
                if station==0 and (mode=="A" or 2<=t<=9):
                    calls=2 if t==9 else 1
                row=dict(**expected,reads=calls,directions="e"*calls)
                check(len(raw[mode])==30 and raw[mode][len(merged)-1]=={k:str(v) for k,v in row.items()},
                      f"observed {mode} {t} {station}")
                merged[-1][mode+"_reads"]=calls
    return merged


@functools.cache
def event_order(n):
    # Both Before and Finished contribute the position in ascending registration order.
    value=1
    for i in range(4096):
        if i*1597%4096<n:
            point=((1+i%16*4)<<38) | ((1+i//16%16*4)<<12) | (5+i//256*5)
            value=(31*(31*value+point)+point)%(1<<64)
    return value if value<1<<63 else value-(1<<64)


def annotated(rows,job):
    host.validate(rows,job)
    i=0
    for name,n,warm,length in host.plan(job):
        stock=0 if name=="feed" else n*(length//8)
        for step in range(length):
            t=rows[i]
            check(t["order"]==event_order(t["made"]),"event order")
            stock+=t["added"]-t["made"]
            check(0<=stock and (step!=length-1 or stock==0),"unfinished items")
            yield dict(t,pending=stock,group=job[0],mode=job[1],step=step,
                       spacing_ns=0 if step==0 else t["begin_ns"]-rows[i-1]["begin_ns"])
            i+=1


def timing(root,jars):
    names=[k+".csv.gz" for k in host.JOBS]
    path=root/"runs"
    m=manifest(path,names)
    check(m["sources"]==host.sources() and m["jobs"]==host.JOBS and m["flags"]==lab.FLAGS and
          m["properties"]==lab.PROPS and [tuple(p) for p in m["stages"]]==host.STAGES and
          [tuple(p) for p in m["verify"]]==host.VERIFY,"driver")
    check(all(m["jars"][k]==v for k,v in jars.items()) and len(set(m["jars"].values()))==5,"timed jar")
    data={k:list(annotated(host.records(path/(k+".csv.gz")),k)) for k in host.JOBS}
    for k,rows in data.items():
        ref=data["vA" if k[0]=="v" else "0A"]
        for a,b in zip(ref,rows,strict=k[1]!="D"):
            check(all(a[f]==b[f] for f in ("phase","t","levels","attempts","order","made","added","pending")),"input")
    return data


def nearest(data,q):
    return sorted(data)[math.ceil(q*len(data))-1]


def avg(data,field):
    return stats.mean(t[field] for t in data)


def micro(ns):
    return round(ns/1000,3)


def summary(rows):
    times=[t["wall_ns"] for t in rows]
    return dict(ticks=len(rows),mean_us=micro(avg(rows,"wall_ns")),
                p50_us=micro(nearest(times,.50)),p95_us=micro(nearest(times,.95)),p99_us=micro(nearest(times,.99)),
                max_us=micro(max(times)),over50=sum(t>50_000_000 for t in times),
                over50_pct=round(100*sum(t>50_000_000 for t in times)/len(times),4),
                blocks_us=micro(avg(rows,"blocks_ns")),other_us=micro(avg(rows,"wall_ns")-avg(rows,"blocks_ns")),
                cpu_us=micro(avg(rows,"cpu1")-avg(rows,"cpu0")),
                alloc_B=round(avg(rows,"alloc_B"),2),heap_peak_MiB=round(max(t["heap_B"] for t in rows)/2**20,2),
                saves=sum(t["saves"] for t in rows),qmax=max(max(t["qin"],t["qout"]) for t in rows),
                qlast_max=max((t["qout"] for t in rows if t["t"]==95),default=""),
                done=sum(t["done"] for t in rows),made=sum(t["made"] for t in rows),added=sum(t["added"] for t in rows),
                pending_max=max(t["pending"] for t in rows),pending_end=max((t["pending"] for t in rows if t["t"]==95),default=""))


def windows(rows):
    result=[]
    for k in range(0,len(rows)-19,20):
        chunk=rows[k:k+20]
        result.append(dict(t=k,mean_us=micro(avg(chunk,"wall_ns")),slow=int(sum(t["wall_ns"] for t in chunk)>10**9),
                           made=sum(t["made"] for t in chunk),pending=chunk[-1]["pending"]))
    return result


def grouped(data):
    groups={}
    processes=[]
    checks=[]
    spans=[]
    for job,rows in data.items():
        for name,n,warm,length in host.plan(job):
            part=[t for t in rows if t["phase"]==name]
            if job.startswith("v"):
                checks.append(dict(job=job,phase=name,ticks=len(part),calls=sum(t["calls"] for t in part),
                                   signals=sum(t["signals"] for t in part),made=sum(t["made"] for t in part),
                                   added=sum(t["added"] for t in part),last_pending=part[-1]["pending"]))
                continue
            phase=part[warm:]
            check(len(phase)==96 and phase[0]["t"]==0 and phase[-1]["t"]==95,"coverage")
            groups[job,name]=phase
            debt=peak=0
            for t in phase:
                debt=max(debt+t["wall_ns"]-50_000_000,0)
                peak=max(peak,debt)
            stages=windows(phase)
            alarm=any(all(t["slow"] for t in stages[j:j+3]) for j in range(len(stages)-2))
            spans.extend(dict(job=job,phase=name,**s) for s in stages)
            processes.append(dict(job=job,phase=name,first_tick=phase[0]["tick"],last_tick=phase[-1]["tick"],
                    levels_min=min(t["levels"] for t in phase),levels_max=max(t["levels"] for t in phase),**summary(phase),
                    span_cpu_us=micro((phase[-1]["cpu1"]-phase[0]["cpu0"])/len(phase)),
                    spacing_us=micro(avg(phase[1:],"spacing_ns")),peak_debt_us=micro(peak),
                    last_debt_us=micro(debt),alarm=int(alarm)))
    return groups,processes,checks,spans


def statistics(groups):
    totals=[]
    strat=[]
    for name in PHASES:
        for mode in ("ABD" if name=="idle" else "AB"):
            rows=[t for (job,p),block in groups.items() if p==name and job[1]==mode for t in block]
            totals.append(dict(phase=name,mode=mode,**summary(rows)))
            if name in ("feed","busy","sparse"):
                for event in (True,False):
                    subset=[t for t in rows if bool(t["made"])==event]
                    strat.append(dict(phase=name,mode=mode,event="finish" if event else "other",**summary(subset)))
    return totals,strat


def comparison(left,right):
    a,b=summary(left),summary(right)
    return dict(left_us=a["mean_us"],right_us=b["mean_us"],saved_us=micro(avg(left,"wall_ns")-avg(right,"wall_ns")),
                saved_pct=round(100*(1-avg(right,"wall_ns")/avg(left,"wall_ns")),3),
                blocks_saved_us=micro(avg(left,"blocks_ns")-avg(right,"blocks_ns")),
                p95_saved_us=round(a["p95_us"]-b["p95_us"],3),p99_saved_us=round(a["p99_us"]-b["p99_us"],3),
                alloc_saved_B=round(a["alloc_B"]-b["alloc_B"],2))


def pairs(groups):
    contrasts=[]
    controls=[]
    for p,order in enumerate(host.ORDERS):
        def block(mode,phase):
            return groups[str(p)+mode,phase]
        for phase in PHASES:
            a,b=block("A",phase),block("B",phase)
            contrasts.append(dict(group=p,order=order,phase=phase,pair="AB",**comparison(a,b)))
        if "D" in order:
            contrasts.append(dict(group=p,order=order,phase="idle",pair="BD",
                                   **comparison(block("B","idle"),block("D","idle"))))
        def gain(phase):
            return avg(block("A",phase),"wall_ns")-avg(block("B",phase),"wall_ns")
        controls.append(dict(group=p,order=order,empty_minus_busy_us=micro(gain("idle")-gain("busy")),
                        late_minus_busy_us=micro(gain("again")-gain("busy")),
                        A_first_minus_last_us=micro(avg(block("A","idle"),"wall_ns")-avg(block("A","again"),"wall_ns")),
                        B_first_minus_last_us=micro(avg(block("B","idle"),"wall_ns")-avg(block("B","again"),"wall_ns"))))
    return contrasts,controls


def slices(groups):
    # A run can change significantly even during a 96-tick window.
    result=[]
    for (job,name),rows in groups.items():
        for start in (0,48):
            part=rows[start:start+48]
            result.append(dict(job=job,phase=name,first=start,last=start+47,
                            mean_us=micro(avg(part,"wall_ns")),blocks_us=micro(avg(part,"blocks_ns")),
                            alloc_B=round(avg(part,"alloc_B"),2),made=sum(t["made"] for t in part),
                            max_us=micro(max(t["wall_ns"] for t in part))))
    return result


def flows(data):
    result=[]
    for job,rows in data.items():
        if job[0]=="v" or job[1]=="D":
            continue
        batch=[t for t in rows if t["phase"]=="feed"]
        first=next(t for t in batch if t["added"])
        last=next(t for t in reversed(batch) if t["added"])
        result.append(dict(job=job,ticks=len(batch),first=first["step"],last=last["step"],
                           drained=batch[-1]["step"],drain_ticks=batch[-1]["step"]-last["step"],
                           carry_in=batch[32]["pending"],end=batch[-1]["pending"],
                           added=sum(t["added"] for t in batch),made=sum(t["made"] for t in batch),
                           wall_us=micro(sum(t["wall_ns"] for t in batch)),
                           blocks_us=micro(sum(t["blocks_ns"] for t in batch)),
                           alloc_B=sum(t["alloc_B"] for t in batch)))
    return result


def transitions(data):
    return [dict(job=job,phase=t["phase"],tick=t["tick"],t=t["t"],levels=t["levels"])
            for job,rows in data.items() for i,t in enumerate(rows)
            if not i or rows[i-1]["levels"]!=t["levels"]]


def exposure():
    """Predicted call-site history, not compiler counters. Other callers are outside advance."""
    result=[]
    for mode in "AB":
        prior=0
        for name,n,warm,length in host.STAGES:
            reads=[host.expected(n,name,i,length,mode)[2] for i in range(length)]
            result.append(dict(mode=mode,phase=name,before_phase=prior,warmup=sum(reads[:warm]),
                               before_formal=prior+sum(reads[:warm]),formal=sum(reads[warm:])))
            prior+=sum(reads)
    return result


def write(out,file,rows):
    with (out/(file+".csv")).open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(root,out):
    jars,seen=contract(root)
    data=timing(root,jars)
    groups,runs,checks,spans=grouped(data)
    totals,strata=statistics(groups)
    contrasts,controls=pairs(groups)
    out.mkdir(exist_ok=True,parents=True)
    for file,rows in dict(summary=totals,runs=runs,counters=checks,windows=spans,pairs=contrasts,
                          controls=controls,events=strata,observe=seen,halves=slices(groups),feed=flows(data),
                          levels=transitions(data),exposure=exposure()).items():
        write(out,file,rows)
    points={job+"-"+name:[[micro(t["wall_ns"]),micro(t["blocks_ns"]),t["made"],t["pending"]] for t in rows]
            for (job,name),rows in groups.items()}
    payload=dict(summary=totals,pairs=contrasts,series=points)
    page=Path(__file__).with_name("guard49_view.html").read_text(encoding="utf8")
    (out/"guard.html").write_text(page.replace("__DATA__",json.dumps(payload,separators=(",",":"))),
                                  encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    report(args.experiment,args.output)
