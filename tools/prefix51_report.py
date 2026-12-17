"""Check the extra prefix against both newly measured endpoints."""
import argparse
import json
from pathlib import Path
from statistics import mean
from unittest.mock import patch

import history50_report as old
import history50_events as events
import prefix51_runs as p
from prefix51_runs import check

CONDITIONS=tuple(m+h for h in p.PREFIX for m in "AB")


def read(root,kind):
    with p.settings(kind) as probe,patch.object(old,"CONDITIONS",CONDITIONS):
        result=old.read(root,None if probe==p.base else probe)
    meta=json.loads((root/kind/"manifest.json").read_text())
    ref=old.EXP/kind/"manifest.json"
    check(meta["jars"]==json.loads(ref.read_text())["jars"],"probe jars")
    return result


def prefix(data):
    for job,rows in data.items():
        phase,n,warm,length=p.plan(job)[0]
        part=old.slice_rows(rows,phase,False)
        deliveries=[t["tick"] for t in part if t["made"]]
        check(len(part)==length and deliveries==(list(range(67,284,8)) if n else []),"prefix rounds")
        check(sum(t["made"] for t in part)==n*28,"prefix volume")
        yield dict(job=job,phase=phase,loaded=n,first=deliveries[0] if n else "",
                   last=deliveries[-1] if n else "",pieces=n*28,
                   formal_mean_us=old.us(part[warm:]),total_ms=round(sum(t["wall_ns"] for t in part)/1e6,4))


def differences(data):
    for i,order in enumerate(p.ORDERS):
        for stage in old.STAGES:
            for h in p.PREFIX:
                a,b=[old.stats(old.slice_rows(data[f"m{i}{m}{h}"],stage)) for m in "AB"]
                yield dict(group=i,stage=stage,history=h,order=" ".join(order),
                           A_us=a["mean_us"],B_us=b["mean_us"],
                           **{key:round(a[key]-b[key],3) for key in
                              ("mean_us","blocks_us","p50_us","p95_us","p99_us","alloc_B")})


def contrast(i,stage,metric,values):
    idle,small,full=values
    edge=round(full-idle,3)
    half=round(2*small-idle-full,3)
    return dict(group=i,stage=stage,metric=metric,I=round(idle,3),S=round(small,3),F=round(full,3),
                S_I=round(small-idle,3),F_I=edge,S_F=round(small-full,3),
                twice_above_midpoint=half,passed=int(edge>0 and half>0) if metric=="mean_us" else "")


def contrasts(pairs):
    for stage in old.STAGES:
        for metric in ("mean_us","blocks_us","A_us","B_us"):
            sample=[]
            for i in range(len(p.ORDERS)):
                part={t["history"]:t for t in pairs if t["group"]==i and t["stage"]==stage}
                values=[part[h][metric] for h in "ISF"]
                sample.append(values)
                yield contrast(i,stage,metric,values)
            yield contrast("all",stage,metric,[mean(v) for v in zip(*sample,strict=True)])


def decisions(shifts):
    for stage in old.STAGES:
        case=[t for t in shifts if t["stage"]==stage and t["metric"]=="mean_us"]
        groups=case[:-1]
        check(len(groups)==4 and case[-1]["group"]=="all","blocks")
        count=sum(t["passed"] for t in groups)
        yield dict(stage=stage,positive_edges=sum(t["F_I"]>0 for t in groups),above=count,
                   pooled=case[-1]["passed"],accept=int(count>=3 and case[-1]["passed"]))


def peaks(data):
    for job,rows in data.items():
        part=old.slice_rows(rows,"sparse")
        top=max(part,key=lambda t:t["wall_ns"])
        yield dict(job=job,tick=top["tick"],near=int(404<=top["tick"]<=406),
                   wall_us=top["wall_ns"]/1000,blocks_us=top["blocks_ns"]/1000,
                   other_us=(top["wall_ns"]-top["blocks_ns"])/1000)


def report(root,out):
    main,jfr,save=(read(root,kind) for kind in p.PROBES)
    full=main|jfr|save
    runs,windows=old.process(main)
    pairs=list(differences(main))
    shifts=list(contrasts(pairs))
    with p.settings("runs"),patch.object(old,"CONDITIONS",CONDITIONS):
        totals=old.pooled(main)
        exposure=old.exposure()
        strata=list(old.strata(main))
    tables=dict(prefix=list(prefix(full)),audit=old.audit(full),runs=runs,windows=windows,
                summary=totals,pairs=pairs,contrasts=shifts,decisions=list(decisions(shifts)),
                exposure=exposure,events=strata,peaks=list(peaks(main)),
                saving=list(old.saving(root,save)),**events.analyse(root,jfr))
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        old.previous.write(out,name,rows)
    template=Path(__file__).with_name("prefix51_view.html").read_text(encoding="utf8")
    (out/"history.html").write_text(template.replace("__DATA__",json.dumps(windows,separators=(",",":"))),
                                    encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.root,args.output)
