"""Do not charge GC and serialization twice. Keep empty comparison cells visible."""
from statistics import mean
from cancel110_runs import trace,check,features,LABELS
from off92_report import write,cli


def summarize(part):
    values=sorted(t["wall_ns"] for t in part)
    n=len(values)
    return dict(n=n,slow=sum(t["slow"] for t in part),extreme=sum(t["extreme"] for t in part),
              pct=round(100*sum(t["slow"] for t in part)/n,4) if n else "",
              mean_us=round(mean(values)/1000,3) if n else "",
              p99_us=values[(99*n-1)//100]/1000 if n else "",max_us=values[-1]/1000 if n else "",
              blocks_us=round(mean(t["blocks_ns"] for t in part)/1e3,3) if n else "",
              other_us=round(mean(t["other_ns"] for t in part)/1e3,3) if n else "")


def classify(rows):
    groups=[]
    margins=[]
    for due in (0,1):
        part=[t for t in rows if t["delivery"]==due]
        for rank,t in enumerate(sorted(part,key=lambda x:(-x["wall_ns"],x["step"]))):
            t["extreme"]=int(rank*100<len(part))
        for name in (*LABELS,"none"):
            groups.append(dict(delivery=due,label=name,**summarize([t for t in part if t["label"]==name])))
        for name in LABELS:
            for selected in (0,1):
                margins.append(dict(delivery=due,indicator=name,selected=selected,
                    **summarize([t for t in part if t[name]==selected])))
    check(sum(r["n"] for r in groups)==len(rows),"coverage")
    return dict(summary=groups,margins=margins,extremes=[r for r in rows if r["extreme"]])


def report(root,out):
    write(classify(list(features(trace()))),out)


if __name__=="__main__":
    cli(report)
