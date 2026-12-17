"""Integer-budget counterfactuals over measured tick segments. Ratios in per mille."""
from statistics import mean
from sample93_runs import traces,check
from cross61_report import write,cli

BUDGET=50_000_000
GOALS=(10_000_000,1_000_000,100_000)


def costs(rows,finish,advance):
    # Picoseconds to keep scaling and deadline tests exact.
    return [(due,rest*1000+block*(finish if due else advance)) for due,rest,block in rows]


def evaluate(rows,finish,advance):
    series=costs(rows,finish,advance)
    a=sorted(t for _,t in series)
    d=[t for k,t in series if k]
    ordinary=[t for k,t in series if not k]
    return dict(delivery_permille=finish,ordinary_permille=advance,mean_us=round(mean(a)/1e6,4),
                delivery_us=round(mean(d)/1e6,4),ordinary_us=round(mean(ordinary)/1e6,4),
                p99_us=round(a[(99*len(a)-1)//100]/1e6,4),
                over50=sum(t>BUDGET*1000 for t in a))


def meets(rows,target,finish,advance,tail):
    a=costs(rows,finish,advance)
    if sum(t for _,t in a)>target*1000*len(a):
        return False
    d=[t for k,t in a if k]
    if sum(d)>BUDGET*1000*len(d):
        return False
    return not tail or sum(t>BUDGET*1000 for _,t in a)*100<=len(a)


def maximum(feasible):
    lo,hi=-1,1001
    while hi-lo>1:
        mid=(lo+hi)//2
        if feasible(mid):
            lo=mid
        else:
            hi=mid
    check((lo<0 or feasible(lo)) and (hi>1000 or not feasible(hi)),"boundary")
    return lo


def report(root,out):
    data=list(traces())
    check(len(data)==4,"processes")
    limits=[]
    summary=[]
    frontier=[]
    for job,rows in data+[("pooled",[t for _,part in data for t in part])]:
        for fd,ad in ((1000,1000),(0,1000),(1000,0),(0,0),(250,250),(200,200),(100,100)):
            summary.append(dict(job=job,**evaluate(rows,fd,ad)))
        for goal in GOALS:
            for tail in (0,1):
                ratio=maximum(lambda n:meets(rows,goal,n,n,tail))
                limits.append(dict(job=job,target_us=goal//1000,require_p99=tail,
                                   keep_permille=ratio,speedup=round(1000/ratio,3) if ratio>0 else ""))
        for fd in (*range(0,501,25),1000):
            frontier.append(dict(job=job,delivery_permille=fd,
                  mean_only=maximum(lambda n:meets(rows,GOALS[0],fd,n,False)),
                  with_p99=maximum(lambda n:meets(rows,GOALS[0],fd,n,True))))
    write(dict(summary=summary,limits=limits,frontier=frontier),out)


if __name__=="__main__":
    cli(report)
