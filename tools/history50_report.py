"""Offline reconstruction of experiment 50. Compare process blocks, not independent ticks."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

import guard49_report as previous
import history50_runs as host
import history50_jfr as jfr_probe
import history50_save as save_probe
from history50_runs import check, EXP, lab

CONDITIONS=("AI","BI","AF","BF")
STAGES=("sparse","repeat")
METRICS=("wall_ns","blocks_ns","alloc_B")


def read(root,probe=None):
    path=root/{None:"runs",jfr_probe:"jfr",save_probe:"save"}[probe]
    jobs=probe.JOBS if probe else host.JOBS
    files=[k+".csv.gz" for k in jobs]
    if probe is jfr_probe:
        files.extend(k+"-events.csv.gz" for k in jobs)
    if probe is save_probe:
        files.extend(k+"-save.csv" for k in jobs)
    meta=previous.manifest(path,files)
    expected=host.sources()
    if probe:
        expected.update(probe.sources())
        check(meta["generated"]==hashlib.sha256(probe.transform().encode()).hexdigest(),"instrumentation")
    check(meta["sources"]==expected and meta["jobs"]==jobs and set(meta["warnings"])==set(jobs)
          and meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS,"driver")
    check(meta["plans"]=={k:[list(x) for x in host.plan(k)] for k in CONDITIONS},"plans")
    old=json.loads(host.OLD.read_text())
    check(meta["java"].split()==old["java"].split() and
          all(meta["jars"][k]==old["jars"][k] for k in "AB") and
          (meta["jars"]["time"]!=old["jars"]["time"])==(probe is not None),"build")
    data={}
    for job in jobs:
        rows=host.host.records(path/(job+".csv.gz"))
        host.validate(rows,job)
        check(all(row["saves"]==0 for row in rows),"unexpected global save")
        data[job]=rows
    return data


def slice_rows(rows,name,formal=True):
    return [t for t in rows if t["phase"]==name and (not formal or t["t"]>=0)]


def audit(data):
    # Compare both sparse passages with the actual ordered deliveries of round 49.
    old=host.OLD.parent/"0A.csv.gz"
    check(lab.digest(old)==json.loads(host.OLD.read_text())["files"][old.name],"reference")
    ref=slice_rows(host.host.records(old),"sparse",False)
    fields=("t","attempts","made","added","order")
    checks=[]
    for job,rows in data.items():
        for stage in STAGES:
            part=slice_rows(rows,stage,False)
            pending=64*20
            check(len(part)==len(ref)==160,"window")
            for row,prev in zip(part,ref,strict=True):
                check(all(row[key]==prev[key] for key in fields),"delivery mismatch")
                pending-=row["made"]
                check(pending>=0,"overproduction")
            check(pending==0,"unfinished")
            checks.append(dict(job=job,stage=stage,first=part[0]["tick"],last=part[-1]["tick"],
                made=sum(t["made"] for t in part),pending=pending,deliveries=sum(t["made"]>0 for t in part),
                fingerprint=part[-1]["order"]))
    return checks


def exposure():
    result=[]
    for k in CONDITIONS:
        prior=0
        for name,n,warm,length in host.plan(k):
            def reads(count):
                return (4096 if k[0]=="A" else n)*count+n*(count//8)
            result.append(dict(condition=k,stage=name,before_stage=prior,
                               before_formal=prior+reads(warm),formal=reads(length-warm)))
            prior+=reads(length)
    return result


def stats(rows):
    # Same quantile and CPU definitions as the previous 96-tick formal windows.
    extra=[]
    for t in rows:
        extra.append(dict(t,pending=64*(12-(t["t"]+1)//8)))
    result=previous.summary(extra)
    for field in ("added","pending_max","pending_end"):
        del result[field]
    return result


def us(xs,key="wall_ns"):
    return round(mean(t[key] for t in xs)/1000,3)


def process(data):
    runs=[]
    windows=[]
    for job,rows in data.items():
        for name in STAGES:
            part=slice_rows(rows,name)
            check(len(part)==96 and part[0]["t"]==0 and part[-1]["t"]==95,"coverage")
            mid=part[0]
            end=part[-1]
            debt=peak=0
            for row in part:
                debt=max(0,debt+row["wall_ns"]-50_000_000)
                peak=max(peak,debt)
            twenty=[mean(t["wall_ns"] for t in part[i:i+20]) for i in range(0,80,20)]
            runs.append(dict(job=job,stage=name,first=mid["tick"],last=end["tick"],
                        levels=mid["levels"],**stats(part),
                        span_cpu_us=round((end["cpu1"]-mid["cpu0"])/96000,3),
                        spacing_us=round((end["begin_ns"]-mid["begin_ns"])/95000,3),
                        debt_peak_us=peak/1000,debt_end_us=debt/1000,
                        alarm=int(any(min(twenty[i:i+3])>50_000_000 for i in (0,1)))))
            all_ticks=slice_rows(rows,name,False)
            for i in range(0,160,16):
                s=all_ticks[i:i+16]
                windows.append(dict(job=job,stage=name,start=i-64,first=s[0]["tick"],last=s[-1]["tick"],
                           mean_us=us(s),blocks_us=us(s,"blocks_ns"),max_us=max(t["wall_ns"] for t in s)/1000,
                           alloc_B=round(mean(t["alloc_B"] for t in s),2),made=sum(t["made"] for t in s)))
    return runs,windows


def pooled(data):
    result=[]
    for name in STAGES:
        for condition in CONDITIONS:
            part=[t for job,rows in data.items() if job.endswith(condition) for t in slice_rows(rows,name)]
            check(len(part)==384,"group coverage")
            result.append(dict(stage=name,condition=condition,**stats(part)))
    return result


def paired(data):
    effects=[]
    shifts=[]
    for i,order in enumerate(host.ORDERS):
        for stage in STAGES:
            rows={c:slice_rows(data[str(i)+c],stage) for c in CONDITIONS}
            for hist in "IF":
                a,b=rows["A"+hist],rows["B"+hist]
                x,y=stats(a),stats(b)
                effects.append(dict(group=i,order=" ".join(order),stage=stage,history=hist,
                         A_us=x["mean_us"],B_us=y["mean_us"],saved_us=round(us(a)-us(b),3),
                         blocks_saved_us=round(x["blocks_us"]-y["blocks_us"],3),
                         alloc_saved_B=round(x["alloc_B"]-y["alloc_B"],2),
                         p50_saved_us=round(x["p50_us"]-y["p50_us"],3),
                         p95_saved_us=round(x["p95_us"]-y["p95_us"],3),
                         p99_saved_us=round(x["p99_us"]-y["p99_us"],3)))
            x,y=effects[-2:]
            shifts.append(dict(group=i,stage=stage,empty_saved_us=x["saved_us"],full_saved_us=y["saved_us"],
                            interaction_us=round(y["saved_us"]-x["saved_us"],3),
                            interaction_blocks_us=round(y["blocks_saved_us"]-x["blocks_saved_us"],3),
                            A_full_minus_empty_us=round(y["A_us"]-x["A_us"],3),
                            B_full_minus_empty_us=round(y["B_us"]-x["B_us"],3)))
    return effects,shifts


def strata(data):
    for stage in STAGES:
        for c in CONDITIONS:
            rows=[t for k,block in data.items() if k.endswith(c) for t in slice_rows(block,stage)]
            for label,subset in (("finish",[r for r in rows if r["made"]]),
                                 ("other",[r for r in rows if not r["made"]])):
                yield dict(stage=stage,condition=c,event=label,ticks=len(subset),mean_us=us(subset),
                           blocks_us=us(subset,"blocks_ns"),max_us=max(t["wall_ns"] for t in subset)/1000,
                           alloc_B=round(mean(t["alloc_B"] for t in subset),2))


def peaks(data):
    # Discovery window selected from the first passage after collecting the main runs.
    old={}
    hashes=json.loads(host.OLD.read_text())["files"]
    for i in range(4):
        for mode in "AB":
            job=str(i)+mode
            path=host.OLD.parent/(job+".csv.gz")
            check(lab.digest(path)==hashes[path.name],"peak reference")
            old[job]=host.host.records(path)
    for number,source in [(49,old),(50,data)]:
        for job,rows in source.items():
            part=slice_rows(rows,"sparse")
            check([t["tick"] for t in part]==list(range(348,444)),"peak interval")
            top=max(part,key=lambda t:t["wall_ns"])
            yield dict(experiment=number,job=job,tick=top["tick"],near=int(404<=top["tick"]<=406),
                       wall_us=top["wall_ns"]/1000,blocks_us=top["blocks_ns"]/1000,
                       other_us=(top["wall_ns"]-top["blocks_ns"])/1000)


def save_ticks(job,rows,spans):
    by_tick={t["tick"]:[] for t in rows}
    prev=(0,0)
    for s in spans:
        tick,start=s["tick"],s["start_ns"]
        check(tick in by_tick and start>=0 and (tick,start)>=prev and
              s["duration_ns"]>=0 and s["ok"] in (0,1),"save order")
        prev=(tick,start+s["duration_ns"])
        by_tick[tick].append(s)
    for t in rows:
        calls=by_tick[t["tick"]]
        total=sum(s["duration_ns"] for s in calls)
        remainder=t["wall_ns"]-t["blocks_ns"]-total
        check(remainder>=0 and all(s["start_ns"]+s["duration_ns"]<=t["wall_ns"] for s in calls),
              "save bounds")
        if calls or 403<=t["tick"]<=407:
            yield dict(job=job,tick=t["tick"],calls=len(calls),ok=sum(s["ok"] for s in calls),
                       wall_us=t["wall_ns"]/1000,blocks_us=t["blocks_ns"]/1000,
                       save_us=total/1000,remainder_us=remainder/1000)


def saving(root,controls):
    for job,rows in controls.items():
        with (root/"save"/(job+"-save.csv")).open(encoding="utf8") as f:
            spans=[{k:int(v) for k,v in s.items()} for s in csv.DictReader(f)]
        yield from save_ticks(job,rows,spans)


def report(root,out):
    from history50_events import analyse
    data,jfr,save=read(root),read(root,jfr_probe),read(root,save_probe)
    runs,windows=process(data)
    totals=pooled(data)
    effects,shifts=paired(data)
    diag=analyse(root,jfr)
    tables=dict(summary=totals,runs=runs,windows=windows,events=list(strata(data)),pairs=effects,
                interaction=shifts,exposure=exposure(),audit=audit(data|jfr|save),
                peaks=list(peaks(data)),saving=list(saving(root,save)),**diag)
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        previous.write(out,name,rows)
    payload=dict(summary=totals,pairs=effects,interaction=shifts,windows=windows)
    template=Path(__file__).with_name("history50_view.html").read_text(encoding="utf8")
    (out/"history.html").write_text(template.replace("__DATA__",json.dumps(payload,separators=(",",":"))),
                                    encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    report(args.experiment,args.output)
