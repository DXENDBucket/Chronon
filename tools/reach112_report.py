"""Matching complete cycles, including shifted starts and tails."""
import reach112_runs as d
from off92_report import guard,prev,read,check,write,cli,LO,HI


def tables(meta,data,driver):
    stages=[]
    cycles=[]
    groups={}
    offsets=[]
    for j,(rows,gauges) in data.items():
        guard.probes(rows,gauges,0)
        part=rows[LO:HI]
        check(rows[-1]["pending"]==0 and sum(t["made"] for t in rows)==d.N*64,"tail")
        name=driver.plan(j)[0][0]
        for k in range(LO,HI,8):
            sample=rows[k:k+8]
            check(sum(r["made"] for r in sample)==d.N,"cycle")
            cycles.append(dict(job=j,mode=name,step=k,wall_ns=sum(r["wall_ns"] for r in sample),
                span_ns=rows[k+8]["begin_ns"]-rows[k]["begin_ns"],max_ns=max(r["wall_ns"] for r in sample)))
        for phase in range(8):
            sub=[r for r in part if r["step"]%8==phase]
            offsets.append(dict(job=j,phase=phase,mode=name,**prev.stats(sub)))
        setup=meta["costs"][j]
        check([t[:2] for t in setup]==[[s,d.N] for s in ("CERT60","RELEASE60")],"setup")
        stages.append(dict(job=j,mode=name,**prev.stats(part),
                   span_us=round((rows[HI]["begin_ns"]-rows[LO]["begin_ns"])/360000,3),
                   setup_us=round(sum(t[-1] for t in setup)/360000,3)))
        groups.setdefault((name,driver.variant(j)),[]).extend(part)
    summary=[dict(mode=mode,variant=arm,**prev.stats(part),
             peak_count=max(r["made"] for r in part),direct_calls=sum(r["turns"] for r in part))
             for (mode,arm),part in groups.items()]
    return dict(summary=summary,stages=stages,cycles=cycles,phases=offsets)


def report(root,out):
    meta,data=read(root,d)
    check(len({meta["jars"][key] for key in d.MODES})==1,"one executable")
    write(tables(meta,data,d),out)


if __name__=="__main__":
    cli(report)
