"""Compare identical observer workloads with and without direct binding."""
from pathlib import Path
from statistics import median
from unittest.mock import patch
import csv

import viewers185_report as baseline
import direct186_runs as run
from viewers185_report import cli,write,read,check

FIELDS="step active inserted taken sent checks denied records shortcuts admitted delivered subscribers queries answer hash production wave work reads".split()


def compare(before,after):
    check(len(before)==len(after)==1024,"ticks")
    for i,(a,b) in enumerate(zip(before,after)):
        for key in FIELDS:
            check(a[key]==b[key],f"trajectory {i} {key}")


def gaps(job,scene,rows):
    # Use actual consecutive starts; the last step of a segment has no following start inside it.
    gaps=[b["begin"]-a["begin"]-a["wall"] for a,b in zip(rows,rows[1:])]
    check(min(gaps)>=0,"overlap")
    span=rows[-1]["begin"]+rows[-1]["wall"]-rows[0]["begin"]
    return dict(job=job,scene=scene,span_ms=span/1e6,gap_ms=sum(gaps)/1e6,
                max_gap_us=max(gaps)/1e3,median_gap_us=median(gaps)/1e3,
                elapsed_per_tick_us=span/len(rows)/1e3)


def report(root,out):
    with patch.object(baseline,"d",run):
        baseline.report(root,out)
    cadence=[]
    for j in run.JOBS:
        a=read(run.base.EXP/"runs"/(j+".csv.gz"))
        b=read(root/"runs"/(j+".csv.gz"))
        compare(a,b)
        for i,fan in enumerate(baseline.FAN):
            cadence.append(gaps(j,str(fan) if i else "warm",b[i*128:(i+1)*128]))
    def table(p):
        with (p/"timing.csv").open(encoding="ascii",newline="") as f:
            return {(r["job"],r["scene"]):r for r in csv.DictReader(f) if r["part"]=="all"}
    before,after=table(run.base.EXP),table(out)
    check(before.keys()==after.keys(),"unmatched observations")
    contrast=[]
    for k,b in after.items():
        a=before[k]
        contrast.append(dict(job=k[0],scene=k[1],**{key:round(float(a[key])-float(b[key]),4)
            for key in ("mean_us","view_us","p99_us","cpu_us","alloc_B","over50")}))
    write(dict(cadence=cadence,reflection_minus_direct=contrast),out)


if __name__=="__main__":
    cli(report)
