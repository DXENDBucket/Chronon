"""Require complete state agreement at every tick and event boundary plus two failing controls."""
import cursor71_runs as d
from member63_runs import check,inputs,reporter,write


def verify(job,raw):
    rows=[{k:int(v) for k,v in r.items()} for r in raw]
    check(len(rows)==77,"cases")
    for k in range(25):
        start=0 if k==0 else 5+(k-1)*3
        sample=rows[start:start+(3 if k else 5)]
        n=(63,64,65,129)[(k-1)%4] if k else 2
        seed=k+24*job if k else 0
        for arm,t in enumerate(sample):
            check((t["job"],t["seed"],t["n"],t["arm"])==(job,seed,n,arm),"case order")
            check(0<t["commits"]<=t["events"]<=128*n,"event count")
            if arm<3:
                check(t==dict(sample[0],arm=arm) and t["first"]==-1,"different trace")
            else:
                check(t["first"]>=0 and t["hash"]!=sample[0]["hash"],"unnoticed divergence")
            if k==0:
                size=1 if arm>=3 else 2
                check(t["seen"]==(8 if arm==3 else 7) and t["events"]==t["commits"]==size,"counterexample")
            else:
                check(t["seen"]==-1,"unexpected probe")
    return rows


def report(root,out):
    cases=[]
    for j,raw in inputs(root,d.JAVA,[d.DRIVER],extra=[d.CORE]):
        cases.extend(verify(j,raw))
    groups=[]
    for n in (63,64,65,129):
        part=[t for t in cases if t["arm"]==0 and t["n"]==n]
        events=sum(t["events"] for t in part)
        commits=sum(t["commits"] for t in part)
        groups.append(dict(n=n,seeds=len(part),ticks=128*len(part),before=events,finished=commits,
                           snapshots=256*len(part)+2*(events+commits)))
    write(out,summary=groups,mutants=cases[:5])


if __name__=="__main__":
    reporter(report)
