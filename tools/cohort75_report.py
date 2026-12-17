"""Check differential coverage and mandatory split / merge cases."""
import cohort75_runs as d
from member63_runs import inputs,check,write,reporter

CASES=[(n,w) for n in (128,1024) for w in (8,64,256) if n>=w]


def verify(job,raw):
    keys=[(job,n,w,job*8+k) for n,w in CASES for k in range(1,9)]
    check(len(raw)==len(keys),"coverage")
    rows=[]
    for src,key in zip(raw,keys):
        t={k:int(v) for k,v in src.items()}
        _,n,w,seed=key
        check(tuple(t[k] for k in ("job","n","width","seed"))==key and t["ticks"]==128,"case")
        check(t["checks"]==391*n and n<=t["made"]<=128*n and -(1<<63)<=t["hash"]<1<<63,"comparison")
        check(0<=t["splits"]-t["merges"]<=n//w and t["merges"]>0,"page accounting")
        rows.append(t)
    return rows


def report(root,out):
    all_rows=[]
    for job,raw in inputs(root,d.JAVA,[d.DRIVER],extra=d.EXTRA):
        all_rows.extend(verify(job,raw))
    groups=[]
    for n,w in CASES:
        part=[t for t in all_rows if (t["n"],t["width"])==(n,w)]
        groups.append(dict(n=n,width=w,trials=len(part),**{k:sum(t[k] for t in part)
                      for k in ("ticks","made","splits","merges","checks")}))
    write(out,summary=groups)


if __name__=="__main__":
    reporter(report)
