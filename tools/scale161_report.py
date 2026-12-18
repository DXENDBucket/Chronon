"""Recompute the active geometry, work, costs and pressure with the 56-chunk layout."""
from types import SimpleNamespace
import scale161_runs as d
import scale161_repeat as repeat
from blast158_report import prev,check
from scale160_report import tables,write,cli,detail


def report(root,out):
    samples={}
    def observe(data,j,c,rows,seq,enc,pauses):
        detail(data,j,c,rows,seq,enc,pauses)
        if c[0]>=72*d.PLANE:
            samples[j]={r["step"]:r for r in seq if r["made"] and r["step"]%512 not in (0,504)
                        and not r["possible"] and not r["encodes"]}
    again=SimpleNamespace(JOBS=repeat.JOBS,sources=repeat.sources,bench=d.bench,
                          annotate=d.annotate,CHUNKS=d.CHUNKS)
    with d.layout(),d.old.rectangle():
        result=tables(root,d,observe,False)
        replica=tables(root/"repeat",again,observe,False)
        check(set(replica)==set(result),"outputs")
        for name,values in replica.items():
            result[name].extend(values)
    keys=sorted(set.intersection(*(set(t) for t in samples.values())))
    check(len(samples)==5 and keys,"common steady deliveries")
    for j,items in samples.items():
        part=[items[k] for k in keys]
        result["same_steps"].append(dict(job=j,n=part[0]["size"],**prev.stats(part)))
    write(result,out)


if __name__=="__main__":
    cli(report)
