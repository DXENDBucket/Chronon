"""Keep idle observations separate from the performance of production."""
import noise119_runs as d
from off92_report import read,prev,LO,HI,write,check,cli,guard


def group(job,rows):
    return dict(job=job,**prev.stats(rows),over100us=sum(r["wall_ns"]>100000 for r in rows),
                over1ms=sum(r["wall_ns"]>1000000 for r in rows))


def report(root,out):
    meta,data=read(root,d)
    stages=[]
    allrows=[]
    blocks=[]
    for j,(rows,gauges) in data.items():
        check(len(gauges)==12 and not meta["costs"][j],"empty process")
        for g,(a,b) in zip(gauges,guard.WINDOWS,strict=True):
            check(g["size"]==g["enabled"]==0 and g["step"]==b-1 and all(g[k]==-1 for k in guard.MISSING)
                  and g["end_reset"]<=rows[a]["begin_ns"] and
                  rows[b-1]["begin_ns"]+rows[b-1]["wall_ns"]<=g["begin_finish"],"resources")
        sample=rows[LO:HI]
        stages.append(group(j,sample))
        allrows.extend(sample)
        for a in range(LO,HI,40):
            blocks.append(dict(step=a,span_us=(rows[a+40]["begin_ns"]-rows[a]["begin_ns"])/40000,
                          **group(j,rows[a:a+40])))
    write(dict(summary=[group("all",allrows)],stages=stages,windows=blocks),out)


if __name__=="__main__":
    cli(report)
