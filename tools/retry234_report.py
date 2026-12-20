from collections import defaultdict
import retry234_runs as d
import pace233_report as prev
from pace233_report import r,check,read,write,cli


def validate(stats,coverage):
    check(len(stats)==896 and len(coverage)==768,"length")
    for n,x in enumerate(stats,1):
        check(x["step"]==n and min(x.values())>=0 and x["span"]>0,"order")
        failed=x["generation"]+x["sync"]
        check(failed==x["normal"]+x["waiting"]+x["exceptional"] and
              x["normal"]==x["gen_done"]+x["sync_done"] and
              x["gen_done"]<=x["generation"] and x["sync_done"]<=x["sync"] and
              (x["max_refs"]>0)==(x["generation"]>0),"cause")
        check(x["distinct"]<=failed<=x["distinct"]*x["peak"] and
              (x["peak"]==0 if failed==0 else 1<=x["peak"]<=failed-x["distinct"]+1),"multiplicity")
        check(x["eligible"]>=x["removed"],"pending")
        if n<=768: check(x["initial"]+failed==coverage[n-1]["submitted"],"schedule")


def one(path,j):
    targets=prev.validate(read(path/(j+"-pace233.csv.gz")),d.prev.ISLANDS[j[1]])
    result=r.one(path,j,second_positions=targets)
    stats=read(path/(j+"-retry234.csv.gz"))
    validate(stats,result[-1])
    return result,stats


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-"+s+".csv.gz" for j in d.JOBS for s in ("pace233","retry234")],
               d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        result,stats=one(path,j)
        r.summarize(tables,j,result,default_space=False)
        for w in range(7):
            rows=stats[w*128:(w+1)*128]
            total={k:sum(t[k] for t in rows) for k in rows[0] if k not in ("step","peak","max_refs","span")}
            failed=total["generation"]+total["sync"]
            tables["retries"].append(dict(job=j,stage=w,**total,
                failed=failed,repeats=failed-total["distinct"],peak=max(t["peak"] for t in rows),
                max_refs=max(t["max_refs"] for t in rows),active=sum(t["peak"]>0 for t in rows),
                last=max((t["step"] for t in rows if t["peak"]>0),default=0)))
    write(tables,out)


if __name__=="__main__":
    cli(report)
