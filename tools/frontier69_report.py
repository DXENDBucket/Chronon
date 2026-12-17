"""Continuous unpinned comparison. Charge approval to 120 ticks and retain phase debt."""
from statistics import mean
from unittest.mock import patch

import frontier69_runs as n
import notify60_report as prior
import scale59_report as r
from scale59_report import check,old
from cross61_report import cli,write


def compare(stages,costs):
    pairs=[]
    verdict=[]
    for size in n.SIZES:
        per=[]
        for i in range(len(n.JOBS)//2):
            p,c=[next(t for t in stages if t["job"]==f"{i}A69{arm}" and t["n"]==size) for arm in "PC"]
            start,release=costs[c["job"],size]
            check(p["made"]==c["made"]==size*15 and p["ticks"]==c["ticks"]==120,"equivalence")
            charge=(start+release)/120000
            gain=p["mean_us"]-c["mean_us"]
            info=dict(n=size,group=i,p_us=p["mean_us"],c_us=c["mean_us"],gain_us=round(gain,3),
                      certify_us=old.micro(start),release_us=old.micro(release),charge_us=round(charge,3),
                      net_us=round(gain-charge,3),p_slow=p["slow_windows"],c_slow=c["slow_windows"],
                      p_status=p["status"],c_status=c["status"],
                      restored=int(p["status"]=="behind" and c["slow_windows"]==0),
                      **{"gain_"+k:round(p[k]-c[k],3) for k in
                         ("p50_us","p95_us","p99_us","blocks_us","cpu_us","alloc_B","debt_end_us")})
            per.append(info)
            pairs.append(info)
        net=[t["net_us"] for t in per]
        wins=sum(v>0 for v in net)
        restored=sum(t["restored"] for t in per)
        verdict.append(dict(n=size,mean_gain_us=round(mean(t["gain_us"] for t in per),3),
                    mean_net_us=round(mean(net),3),net_min_us=min(net),net_max_us=max(net),wins=wins,
                    p_slow=sum(t["p_slow"] for t in per),c_slow=sum(t["c_slow"] for t in per),
                    restored=restored,strict_restored=sum(int(t["restored"] and t["c_status"]=="within") for t in per),
                    pass_capacity=int(wins==3 and restored>=2)))
    return pairs,verdict


def recoveries(data):
    for j,(rows,_) in data.items():
        for size in n.SIZES:
            yield from recovery(j,size,[t for t in rows if t["size"]==size])


def recovery(job,size,rows):
    debt=0
    balances=[]
    for t in rows:
        debt=max(0,debt+t["wall_ns"]-r.BUDGET)
        balances.append(debt)
    for index in range(71,183,8):
        count=next((k for k in range(8) if not balances[index+k]),-1)
        yield dict(job=job,n=size,tick=rows[index]["tick"],debt_us=old.micro(balances[index]),
                   cleared_after=count,before_next_us=old.micro(balances[index+7]))


def report(root,out):
    folder=root/"runs"
    meta=r.metadata(folder,n.JOBS,n.sources(),n.hashes(),n.plan,"PC")
    with patch.object(prior,"n",n):
        cost=prior.approval(meta)
    data={}
    for j in n.JOBS:
        rows=list(n.annotated(n.h.host.records(folder/(j+".csv.gz")),j))
        gauges=r.pressure(folder/(j+"-pressure.csv"))
        check(len(gauges)==len(n.SIZES)*4,"windows")
        data[j]=rows,gauges
    tables=r.analyze(data)
    tables["recovery"]=list(recoveries(data))
    tables["pairs"],tables["verdict"]=compare(tables["stages"],cost)
    write(tables,out)


if __name__=="__main__":
    cli(report)
