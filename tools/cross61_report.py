"""Recover every production interval and paired contrast. No cross-arm concatenation for debt."""
import argparse
import json
from pathlib import Path
from statistics import mean

import cross61_runs as x
from cross61_runs import check,h,lab,r
from scale59_report import old,prev

CONTRASTS=("PQ","BP","BC","PC")


def read(root,driver,probe):
    folder=root/"runs"
    names=[j+suffix for j in driver.JOBS for suffix in (".csv.gz","-pressure.csv")]
    m=old.manifest(folder,[probe,*names])
    original=json.loads(x.base.OLD.read_text())
    check(m["jobs"]==driver.JOBS and m["sources"]==driver.sources() and
          m["generated"]==driver.hashes() and m["flags"]==lab.FLAGS and
          m["properties"]==lab.PROPS and m["java"].split()==original["java"].split(),"driver")
    check(m["plans"]=={j:list(map(list,driver.plan(j))) for j in driver.JOBS}
          and m["jars"]["A"]==original["jars"]["A"] and set(m["jars"])==set("AVX")
          and len(set(m["jars"].values()))==3,"configuration")
    driver.verify_spy(folder/probe)
    data={}
    for j in driver.JOBS:
        rows=list(driver.annotated(h.host.records(folder/(j+".csv.gz")),j))
        gauges=r.pressure(folder/(j+"-pressure.csv"))
        check(len(rows)==16*len(gauges)==x.LENGTH,"coverage")
        for i,g in enumerate(gauges):
            r.interval(rows[i*16:(i+1)*16],g)
        data[j]=rows,gauges
    return data


def stats(rows):
    return dict(**prev.stats(rows),hits=sum(t["hits"] for t in rows),skipped=sum(t["skipped"] for t in rows))


def difference(table,pair):
    a,b=map(table.get,pair)
    return {k:round(a[k]-b[k],3) for k in
            ("mean_us","p50_us","p95_us","p99_us","cpu_us","blocks_us","other_us","alloc_B")}


def decisions(pairs,contrasts):
    for phase in ("all","progress","finish"):
        values={q:[p["mean_us"] for p in pairs if p["contrast"]==q and p["phase"]==phase] for q in contrasts}
        check(all(len(v)==4 for v in values.values()),"pairs")
        band=max(map(abs,values[contrasts[0]]))
        for key,vals in values.items():
            avg=mean(vals)
            wins=sum(t>0 for t in vals)
            agree=sum(t*avg>0 for t in vals)
            yield dict(phase=phase,contrast=key,positive=wins,avg_us=round(avg,3),
                       min_us=min(vals),max_us=max(vals),placebo_max_us=band,
                       signal=int(agree>=3 and abs(avg)>band))


def analyze(data,arms,contrasts):
    windows,local,paired,per,audit,totals=[],[],[],[],[],[]
    for job,(rows,gauges) in data.items():
        audit.append(dict(job=job,**prev.chronological(rows)))
        block=[]
        for i,g in enumerate(gauges):
            part=rows[i*16:i*16+16]
            check(len({t["arm"] for t in part})==1 and sum(t["made"] for t in part)==2*part[0]["size"],"cycle")
            arm=part[0]["arm"]
            info=stats(part)
            windows.append(dict(job=job,arm=arm,block=i,formal=int(i>=8),**info,**g))
            if i>=8:
                block.append((arm,info))
        for no in range(4):
            grouped=dict(block[4*no:4*no+4])
            check(set(grouped)==set(arms),"permutation")
            for q in contrasts:
                local.append(dict(job=job,quarter=no,contrast=q,**difference(grouped,q)))
    for phase,kind in (("all",None),("progress",False),("finish",True)):
        pool={arm:[] for arm in arms}
        for job,(rows,_) in data.items():
            table={}
            for arm in arms:
                part=[t for t in rows if t["t"]>=0 and t["arm"]==arm and (kind is None or bool(t["made"])==kind)]
                check(len(part)=={"all":64,"progress":56,"finish":8}[phase],"balance")
                pool[arm].extend(part)
                table[arm]=stats(part)
                per.append(dict(job=job,phase=phase,arm=arm,**table[arm]))
            for q in contrasts:
                paired.append(dict(job=job,phase=phase,contrast=q,**difference(table,q)))
        for arm,part in pool.items():
            totals.append(dict(phase=phase,arm=arm,**stats(part)))
    return dict(audit=audit,windows=windows,local=local,pairs=paired,process=per,summary=totals,
                verdict=list(decisions(paired,contrasts)))


def write(tables,out):
    out.mkdir(exist_ok=True,parents=True)
    for name,rows in tables.items():
        old.write(out,name,rows)


def report(root,out):
    write(analyze(read(root,x,"observer61.csv"),"PQBC",CONTRASTS),out)


def cli(fn):
    parser=argparse.ArgumentParser(description=fn.__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    fn(args.root,args.output)


if __name__=="__main__":
    cli(report)
