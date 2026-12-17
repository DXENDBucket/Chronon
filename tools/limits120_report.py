"""Matched differences with and without a long full prefix. Physical occupancy is identical."""
import limits120_runs as d
from off92_report import read,measure,stats,charge,guard,LO,HI,write,check,cli


def analyze(meta,data):
    check(meta["jars"]["P"]==meta["jars"]["C"],"same build")
    stages=[]
    cycles=[]
    windows=[]
    samples={}
    for j,(rows,g) in data.items():
        guard.probes(rows,g,0)
        cost=charge(meta,j,61440,True)
        s,w,c=measure(j,rows,61440,LO,HI,cost)
        stages.append(s)
        windows.extend(w)
        cycles.extend(c)
        samples.setdefault(d.plan(j)[0][0],[]).extend(rows[LO:HI])
    summary=[dict(mode=name,skipped=sum(t["slots"] for t in part),**stats(part)) for name,part in samples.items()]
    pairs=[]
    index={r["job"]:r for r in stages}
    for i in range(3):
        for metric in ("delivery_mean_us","advance_mean_us","mean_us","p99_us","cpu_us","alloc_B","cost_us"):
            fp,fc,lp,lc=[index[f"{i}A120"+k][metric] for k in ("frontP","frontC","lateP","lateC")]
            pairs.append(dict(group=i,metric=metric,front_gain=round(fp-fc,3),late_gain=round(lp-lc,3),
                scan_cost=round(lp-fp,3),hint_cost=round(lc-fc,3),difference=round(lp-lc-fp+fc,3)))
    return dict(summary=summary,cycles=cycles,windows=windows,stages=stages,pairs=pairs)


def report(root,out):
    write(analyze(*read(root,d)),out)


if __name__=="__main__":
    cli(report)
