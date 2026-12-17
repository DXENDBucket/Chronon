"""Test exact adversarial coverage against the observed physical dispatch counts."""
import replay115_runs as d
from replay115_runs import N,host,check
from off92_report import cli,write,LO,HI
from reach112_report import read


def report(root,out):
    _,observed=read(host.EXP,host)
    checks=[]
    for job,(rows,_) in observed.items():
        mode=host.plan(job)[0][0]
        mixed=int(mode=="single")
        calls=sum(r["turns"] for r in rows[LO:HI])
        target=2*(N+7*512*mixed) if job.endswith("C") else 16*N
        check(calls==45*target,"model")
        checks.append(dict(job=job,mode=mode,expected=target,observed=calls//45))
    summary=[]
    scenarios=[]
    for width in d.WIDTHS:
        groups=N//width
        summary.append(dict(width=width,phases=groups,kill_count=groups,kill_pct=round(100/width,6),
                            exposed_by_one=width,extra_turns_one=14*width))
        for k in d.RATES:
            counts={key:d.count(points,width) for key,points in d.cases(k,width)}
            check(counts["stripes"]==min(k,groups),"tight adversary")
            scenarios.append(dict(width=width,late=k,groups=groups,**counts,
                expected_random=round(d.expected(N,width,k),6),
                extra_turns=14*width*counts["stripes"],worst_ratio=1+7*width*counts["stripes"]/N))
    write(dict(summary=summary,scenarios=scenarios,checks=checks),out)


if __name__=="__main__":
    cli(report)
