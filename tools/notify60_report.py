"""Evaluate paired full-server windows, callback contract and one-time layout approval."""
import argparse
import json
from pathlib import Path
from statistics import mean

import notify60_runs as n
import scale59_report as r
from notify60_runs import lab,check,s
from scale59_report import old

TEMPLATE=Path(__file__).with_name("notify60_view.html")


def approval(meta):
    result={}
    check(set(meta["costs"])==set(n.JOBS),"cost jobs")
    for job in n.JOBS:
        raw=meta["costs"][job]
        expect=[(kind,size) for size in n.SIZES for kind in ("CERT60","RELEASE60")] if job[-1]=="C" else []
        check([(k,size) for k,size,value in raw]==expect and all(v>0 for k,size,v in raw),"costs")
        for size in n.SIZES:
            pair=[v for k,count,v in raw if count==size]
            result[job,size]=tuple(pair) if pair else (0,0)
    return result


def contract(root):
    data=n.c.verify(root/"contract")
    result=[]
    for job,rows in data.items():
        for i in range(3):
            part=rows[i*8:i*8+8]
            result.append(dict(job=job,phase=i,sensor=part[0]["sensor"],eligible=part[0]["eligible"],
                    **{k:sum(t[k] for t in part) for k in ("dirty","notify","seen")},output=part[-1]["output"]))
    return result


def compare(stages,costs):
    pairs=[]
    verdict=[]
    for size in n.SIZES:
        per=[]
        for i in range(len(n.ORDER)):
            p,c=[next(t for t in stages if t["job"]==f"{i}A60{arm}" and t["n"]==size) for arm in "PC"]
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


def view(data,costs):
    encoded={}
    for j,(rows,gauges) in data.items():
        for size in n.SIZES:
            part=[t for t in rows if t["size"]==size]
            initial,_=r.debt(part[:64],0)
            check(len(part)==184,"view coverage")
            encoded[f"{size}-{j[0]}-{j[-1]}"]=dict(start=initial,cost=sum(costs[j,size]),
                ticks=[[t["wall_ns"],t["blocks_ns"],t["alloc_B"],t["made"]] for t in part[64:]])
    template=TEMPLATE.read_text(encoding="utf8")
    check(template.count("__RECORDS__")==1,"template")
    return template.replace("__RECORDS__",json.dumps(encoded,separators=(",",":")))


def alerts(data):
    # Secondary only. A 20-tick interval can contain either two or three deliveries.
    for j,(rows,gauges) in data.items():
        for size in n.SIZES:
            ticks=[t for t in rows if t["size"]==size and t["t"]>=0]
            check(len(ticks)==120,"alert coverage")
            sums=[sum(t["wall_ns"] for t in ticks[i:i+20]) for i in range(101)]
            starts=[i for i in range(61) if min(sums[i],sums[i+20],sums[i+40])>20*r.BUDGET]
            yield dict(job=j,n=size,first_alert=starts[0] if starts else "",starts=len(starts),
                       total_starts=61,slow20=sum(v>20*r.BUDGET for v in sums),total20=101,
                       worst20_mean_us=old.micro(max(sums)/20),min20_mean_us=old.micro(min(sums)/20))


def report(root,out):
    path=root/"runs"
    meta=r.metadata(path,n.JOBS,n.sources(),n.hashes(),n.plan,"PC")
    check(meta["contract"]==lab.digest(root/"contract/manifest.json"),"contract digest")
    costs=approval(meta)
    data=r.read(path,n.JOBS,n.plan,s.annotated)
    results=r.analyze(data)
    results["alerts"]=list(alerts(data))
    results["contract_summary"]=contract(root)
    results["pairs"],results["verdict"]=compare(results["stages"],costs)
    html=view(data,costs)
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in results.items():
        old.write(out,name,rows)
    (out/"capacity.html").write_text(html,encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
