"""Recheck transfer cuts and fault fixtures offline. Local checkpoint names and content are not archived."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
import tempfile

from foundry181_report import disk
import vault190 as v
import vault190_runs as run

FIELDS="files dirs logical_B region_B manifest_B stored_B inherited_B refs verified".split()
TIMES="save_ns restore_ns save_cpu_ns restore_cpu_ns".split()


def read(path):
    with path.open(encoding="ascii",newline="") as f:
        return [{k:s if k in ("scene","method","fault") else int(s) for k,s in r.items()}
                for r in csv.DictReader(f)]


def aggregates(rows,scenes):
    summary=[]
    costs=[]
    expected=[(s,rep,m,i) for s in scenes for rep,order in enumerate(run.ORDERS)
              for m in order for i in range(3 if s=="fixture" else 2)]
    v.require([(r["scene"],r["rep"],r["method"],r["step"]) for r in rows]==expected,"run order")
    for scene in scenes:
        base={}
        for method in v.METHODS:
            data=[r for r in rows if r["scene"]==scene and r["method"]==method]
            size=64  # The single current-generation pointer.
            nominal=0
            for step in range(3 if scene=="fixture" else 2):
                group=[r for r in data if r["step"]==step]
                row=group[0]
                v.require(all(r["verified"]==1 and all(r[k]>=0 for k in TIMES) and
                    all(r[k]==row[k] and r[k]>=0 for k in FIELDS) for r in group),"unstable or failed cut")
                shape=tuple(row[k] for k in ("logical_B","region_B","files","dirs"))
                v.require(shape==base.setdefault(step,shape),"mismatched input")
                total=row["logical_B"]
                inherited=row["inherited_B"]
                v.require((step>0 or inherited==0) and total>=row["region_B"]>0 and
                          (method!="copy" or row["stored_B"]==total) and
                          row["stored_B"]+inherited<=total,"accounting")
                nominal+=total
                new=row["stored_B"]+row["manifest_B"]+64*(step==0)
                size+=row["stored_B"]+row["manifest_B"]
                record=dict(scene=scene,method=method,step=step)
                costs.append(dict(**record,**{k:row[k] for k in FIELDS},extra_B=new,cumulative_B=size,
                                  within_B=total-row["stored_B"]-inherited))
                times=dict(**record,n=len(group))
                for k in TIMES:
                    values=[r[k]/1e6 for r in group]
                    for label,f in (("min",min),("median",median),("max",max)):
                        times[k[:-3]+"_"+label+"_ms"]=round(f(values),5)
                summary.append(times)
            costs[-1]["all_logical_B"]=nominal
    totals=[]
    for r in costs:
        if "all_logical_B" in r:
            nominal=r.pop("all_logical_B")
            totals.append(dict(scene=r["scene"],method=r["method"],original_B=nominal,
                        total_B=r["cumulative_B"],ratio=round(r["cumulative_B"]/nominal,6)))
    return costs,summary,totals


def report(root,out):
    raw=root/"runs"
    meta=json.loads((raw/"summary.json").read_text(encoding="ascii"))
    v.require(meta["sources"]==run.sources() and meta["cases"] in (["fixture"],["fixture","sealed"])
              and meta["files"]==[v.sha((raw/f).read_bytes()) for f in ("samples.csv","faults.csv")],"archive")
    rows=read(raw/"samples.csv")
    faults=read(raw/"faults.csv")
    costs,times,totals=aggregates(rows,meta["cases"])
    with tempfile.TemporaryDirectory() as folder:
        scratch=Path(folder)
        worlds=run.fixture(scratch)
        for cut in run.STEPS:
            disk(run.PUBLIC,cut)
        v.require(run.glitches(scratch,worlds)==faults,"fault replay")
        for method in v.METHODS:
            replay=run.sample(scratch,"fixture",0,method,worlds)
            expected=[r for r in rows if r["scene"]=="fixture" and r["method"]==method and not r["rep"]]
            v.require(all(a[k]==b[k] for a,b in zip(replay,expected,strict=True) for k in FIELDS),
                      "synthetic content mismatch")
    out.mkdir(parents=True,exist_ok=True)
    for name,table in (("generations",costs),("timing",times),("totals",totals),("faults",faults)):
        run.write(out/(name+".csv"),table)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.root,args.output)
