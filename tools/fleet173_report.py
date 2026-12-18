"""Reconstruct every logical transfer, including the held station's final two products."""
from collections import defaultdict
import csv
import gzip
import io
import json
import re
from statistics import mean,median

import fleet173_runs as d
import play172_report as ref
from cross61_report import old,write,cli,check


def measure(sample):
    def avg(key):
        return mean(row[key] for row in sample)
    wall=sorted(row["wall"] for row in sample)
    def quantile(n):
        return wall[(len(wall)*n-1)//100]/1000
    return dict(ticks=len(sample),mean_us=round(mean(wall)/1000,3),p50_us=quantile(50),
          p95_us=quantile(95),p99_us=quantile(99),max_us=max(wall)/1000,
          over50=sum(v>50000000 for v in wall),over50_pct=round(100*sum(v>50000000 for v in wall)/len(wall),4),
          cpu_us=round(avg("cpu")/1000,3),alloc_B=round(avg("alloc"),2),
          heap_peak_MiB=round(max(r["heap"] for r in sample)/2**20,2),
          queue_peak=max(r["queue"] for r in sample),advance_us=round(avg("advance")/1000,3),
          state_us=round(avg("storage")/1000,3),produced=sum(r["made"] for r in sample))


def read(path):
    with gzip.open(path,"rt",encoding="ascii") as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]


def active(rows):
    for idx,r in enumerate(rows):
        check(idx==r["tick"] and r["wall"]>0 and min(r.values())>=-1 and
              r["advance"]+r["storage"]<=r["wall"] and
              all(r[k]>=0 for k in r if k!="held"),"clock")
        if idx:
            prev=rows[idx-1]
            check(prev["begin"]+prev["wall"]<=r["begin"],"ordering")
    result=[]
    prior=0
    for r in rows:
        if not r["storage"]:
            check(r["advance"]==r["made"]==0 and r["total"]==prior,"idle")
            continue
        age=len(result)+1
        shared=min(1033,age)
        middle=max(0,age-d.HOLD)
        total=ref.stock(shared)[4]*(d.LINES-1)+ref.stock(middle)[4]
        check(age<=1033+d.HOLD and r["base"]==shared and r["n"]==d.LINES and
              r["held"]==(d.SELECTED if age<=d.HOLD else -1) and r["exceptions"]==int(middle<1033)
              and r["total"]==total and r["made"]==total-prior,"state "+str(age))
        prior=total
        result.append(r)
    check(len(result)==1033+d.HOLD and prior==d.LINES*128,"lifetime")
    free=result[d.HOLD:]
    check(free[-1]["tick"]-free[0]["tick"]==1032,"uninterrupted")
    return result


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,[j+ext for j in d.JOBS for ext in (".csv.gz",".txt",".dat","-gc.txt")])
    previous=json.loads((ref.d.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==d.JOBS and m["sources"]==d.sources() and m["snapshot"] and
          m["server"]==previous["server"] and m["flags"]==d.lab.FLAGS,"inputs")
    tables=defaultdict(list)
    groups=defaultdict(list)
    for j in d.JOBS:
        text=(path/(j+".txt")).read_text()
        mode="scalar" if j.endswith("R") else "shared"
        check(text.startswith("\n".join(x[5:] for x in ref.HEADER)) and
              f"mode={mode} lines=311296 stacks=2 phase=128/1033 selected=155648 exceptions=1 produced=4358130" in text
              and text.count("complete physical=")==1 and "age=1033 Counts[reserve=0, supply=0, hopper=0, press=0, product=128]" in text
              and not re.search(r"players=[1-9]",text),"real host")
        check(ref.state(path/(j+".dat"))==(1033,d.SELECTED,d.LINES*128,{}),"disk")
        rows=read(path/(j+".csv.gz"))
        sample=active(rows)
        free=sample[d.HOLD:]
        for part,seq in (("all_active",sample),("hold",sample[:d.HOLD]),("post",free),
                         ("ordinary",free[:905]),("catch_up",free[905:])):
            tables["timing"].append(dict(job=j,part=part,**measure(seq)))
            groups[j[-1],part].extend(seq)
        lag=peak=over=0
        for r in free:
            lag=max(0,lag+r["wall"]-50000000)
            peak=max(peak,lag)
            over+=int(lag>0)
        span=free[-1]["begin"]+free[-1]["wall"]-free[0]["begin"]
        intervals=[b["begin"]-a["begin"] for a,b in zip(free,free[1:])]
        tables["completion"].append(dict(job=j,post_ms=span/1e6,max_gap_ms=max(intervals)/1e6,
            avg_period_ms=round(mean(intervals)/1e6,5),debt_ticks=over,peak_lag_ms=peak/1e6,end_lag_ms=lag/1e6,
            max_20_ms=max(sum(r["wall"] for r in free[k:k+20]) for k in range(len(free)-19))/1e6,
            final=d.LINES*128,exceptions=free[-1]["exceptions"],end_queue=free[-1]["queue"],
            idle_ticks=len(rows)-len(sample)))
    tables["groups"]=[dict(arm=k[0],part=k[1],**measure(v)) for k,v in groups.items()]
    write(tables,out)


if __name__=="__main__":
    cli(report)
