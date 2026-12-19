"""Audit order and budget probes separately from 214-clock-only A/B trials."""
from collections import defaultdict
import cover219_report as r
from cover219_report import check,read,write,cli
import scan220_runs as d


def validate(rows,cover,loop,verify):
    check(len(rows)==len(cover)==len(loop)==768,"length")
    for i,(s,c,t) in enumerate(zip(rows,cover,loop,strict=True),1):
        check(i==s["step"] and min(s.values())>=0,"sequence")
        check(s["unloads"]==t["unload_n"] and s["tick_visible"]==c["holders"] and
              s["checks"]==c["saveChecks"],"cross checks")
        check(s["saved"]<=s["attempted"]<=s["timed"]<=s["ready"]<=s["accessible"]
              <=s["checks"]<=s["visible"],"stages")
        capped=s["unloads"]+s["checks"]-s["budget"]
        exhausted=s["budget"]-s["checks"]-s["denied"]
        check(0<=capped<=s["unloads"] and 0<=exhausted<=s["unloads"] and
              20*capped<=s["saved"]<=20*capped+19*(s["unloads"]-capped),"exit")
        if verify:
            check(s["verified_tick"]==s["tick_visible"] and s["reused"]<=s["unloads"] and
                  s["verified_scan"]<=s["checks"] and
                  (s["reused"]!=s["unloads"] or s["verified_scan"]==s["checks"]),"reference identity")
            check(s["copied"]<=s["tick_visible"],"copy")
        else:
            check(not any(s[k] for k in ("builds","copied","reused","verified_tick","verified_scan")),"baseline")


def one(path,j):
    result=r.one(path,j)
    mode=d.MODES[j[1]]
    traced=mode in ("trace","verify")
    keys=(path/(j+"-scan.txt")).read_text().splitlines()
    want=[] if mode=="off" else ["aqb "+mode,"aqs "+mode]
    if traced: want.append("measured 768")
    check(sorted(keys)==sorted(want),"installed hooks")
    scan=[]
    if traced:
        scan=read(path/(j+"-scan220.csv.gz"))
        validate(scan,result[-1],result[1],mode=="verify")
    return result,scan


def report(root,out):
    path=root/"runs"
    files=r.names(d.JOBS)+[j+"-scan.txt" for j in d.JOBS]
    files.extend(j+"-scan220.csv.gz" for j in d.JOBS if j[1] in "RV")
    r.metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        result,scan=one(path,j)
        r.summarize(tables,j,result)
        if scan:
            for name,l,h in r.SCENES:
                block=scan[l:h]
                tables["gate"].append(dict(job=j,scene=name,n=len(block),
                    **{k:sum(s[k] for s in block) for k in scan[0] if k!="step"}))
    pairs(tables)
    write(tables,out)


def pairs(tables):
    stats={v["job"]:dict(v) for v in tables["timing"] if v["scene"]=="steady" and v["part"]=="all" and
           v["scope"]=="loop"}
    for v in tables["sections"]:
        if v["scene"]=="steady" and v["name"] in ("unload","chunks"):
            stats[v["job"]][v["name"]+"_us"]=v["mean_us"]
    for i in range(3):
        a,b=stats[f"{i}BU"],stats[f"{i}AU"]
        tables["pairs"].append(dict(group=i,**{k:b[k]-a[k] for k in (
            "mean_us","p99_us","cpu_us","cycles","alloc_B","host_us","engine_us","chunks_us","unload_us")}))


if __name__=="__main__":
    cli(report)
