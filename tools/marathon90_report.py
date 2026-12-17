"""Continuous, phase-aligned evidence. Startup and drain must pass too."""
import json
from unittest.mock import patch

import marathon90_runs as d
import marathon90_analysis as a
import notify60_report as prior
import scale59_report as r
from cross61_report import write,cli
from marathon90_runs import check


def render(data, out):
    series=[{arm:[t["wall_ns"] for t in data[f"{i}A90{arm}"][0]] for arm in "PC"}
            for i in range(len(d.JOBS)//2)]
    page=(d.EXP/"chart.html.in").read_text(encoding="utf8")
    check(page.count("__ROWS__")==1,"chart data slot")
    generated=page.replace("__ROWS__",json.dumps(series,separators=(",",":")))
    (out/"latency.html").write_text(generated,encoding="utf8",newline="\n")


def report(root,out):
    folder=root/"runs"
    meta=r.metadata(folder,d.JOBS,d.sources(),d.hashes(),d.plan,"PC")
    with patch.object(prior,"n",d):
        costs=prior.approval(meta)
    data={}
    for j in d.JOBS:
        rows=list(d.annotated(d.h.host.records(folder/(j+".csv.gz")),j))
        data[j]=rows,r.pressure(folder/(j+"-pressure.csv"))
    tables=a.analyze(data)
    pairs=[]
    n=a.N
    for i in range(len(d.JOBS)//2):
        p,c=[next(t for t in tables["stages"] if t["job"]==f"{i}A90{arm}") for arm in "PC"]
        start,release=costs[c["job"],n]
        check(p["made"]==c["made"]==n*45 and p["ticks"]==c["ticks"]==a.FORMAL_TICKS,"equivalence")
        gain=p["mean_us"]-c["mean_us"]
        pairs.append(dict(n=n,group=i,p_us=p["mean_us"],c_us=c["mean_us"],gain_us=round(gain,3),
                    certify_us=r.old.micro(start),release_us=r.old.micro(release),
                    net_us=round(gain-(start+release)/1000/a.FORMAL_TICKS,3),
                    p_slow=p["slow_windows"],c_slow=c["slow_windows"],
                    p_status=p["status"],c_status=c["status"],
                    **{"gain_"+k:round(p[k]-c[k],3) for k in
                       ("p50_us","p95_us","p99_us","blocks_us","cpu_us","alloc_B","debt_end_us")}))
    tables["pairs"]=pairs
    levels=[]
    for job,(rows,_) in data.items():
        for count,length in ((3,120),(1,240)):
            part=[row for row in rows[a.FORMAL_LO:a.FORMAL_HI] if row["levels"]==count]
            check(len(part)==length,"dimension segment")
            levels.append(dict(job=job,levels=count,first=part[0]["step"],last=part[-1]["step"],
                               **r.prev.stats(part)))
    tables["levels"]=levels
    short=[]
    for job,(rows,_) in data.items():
        streak=0
        for start in range(a.FORMAL_LO,a.FORMAL_HI,20):
            sample=rows[start:start+20]
            total=sum(row["wall_ns"] for row in sample)
            streak=streak+1 if total>20*r.BUDGET else 0
            short.append(dict(job=job,first=start,last=start+19,made=sum(row["made"] for row in sample),
                              total_us=r.old.micro(total),streak=streak,alert=int(streak>=3)))
    tables["short"]=short
    write(tables,out)
    render(data,out)


if __name__=="__main__":
    cli(report)
