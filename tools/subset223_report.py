"""Audit the exact visible partition and paid gameplay before reading performance."""
from collections import defaultdict
import cover219_report as r
from cover219_report import check,read,write,cli
from scan220_report import pairs
import subset223_runs as d


def validate(rows,cover,verify):
    check(len(rows)==len(cover)==768,"length")
    for i,(s,c) in enumerate(zip(rows,cover,strict=True),1):
        check(i==s["step"] and min(s.values())>=0,"index")
        check(s["queries"]==c["holders"] and s["ticking"]==c["ticking"] and
              s["ticking"]<=s["queries"]<=s["visible"],"queries")
        if verify:
            check(s["verified"]==s["visible"]==s["queries"]+s["skipped"],"partition")
            check(s["examined"]<=s["visible"] and s["selected"]<=s["examined"],"construction")
        else:
            check(s["queries"]==s["visible"] and all(s[k]==0 for k in (
                "builds","examined","selected","reused","raw","resumed","verified","skipped")),"baseline")


def one(path,j,*,second_positions=None):
    result=r.one(path,j,second_positions=second_positions)
    mode=d.MODES[j[1]]
    traced=mode in ("trace","verify")
    keys=(path/(j+"-subset.txt")).read_text().splitlines()
    want=[] if mode=="off" else [k+" "+mode for k in ("apz","aqb","aqs")]
    if traced: want.append("measured 768")
    check(sorted(keys)==sorted(want),"installed hooks")
    trace=[]
    if traced:
        trace=read(path/(j+"-subset223.csv.gz"))
        validate(trace,result[-1],mode=="verify")
    return result,trace


def report(root,out):
    path=root/"runs"
    files=r.names(d.JOBS)+[j+"-subset.txt" for j in d.JOBS]
    files.extend(j+"-subset223.csv.gz" for j in d.JOBS if j[1] in "RV")
    r.metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        result,trace=one(path,j)
        r.summarize(tables,j,result)
        if trace:
            for name,l,h in r.SCENES:
                block=trace[l:h]
                tables["membership"].append(dict(job=j,scene=name,n=len(block),
                    **{k:sum(s[k] for s in block) for k in trace[0] if k!="step"}))
    pairs(tables)
    write(tables,out)


if __name__=="__main__":
    cli(report)
