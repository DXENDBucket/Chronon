"""Use the 305 movement, inventory and timing checks, including the two extra reader worlds."""
import argparse
from pathlib import Path
from unittest.mock import patch
import walking305_report as old
import return308_runs as d
import footprint305 as foot
from revision290_report import rows,write


def report(root,out,ref,stopped=None):
    # Build the fingerprint before substituting the 305 provider used by d.sources itself.
    inputs=d.sources()
    with patch.object(old.d,"JOBS",d.JOBS),patch.object(old.d,"sources",return_value=inputs),patch.object(foot,"JOBS",d.JOBS):
        if stopped:foot.capture(root,stopped)
        old.verify(root,out,ref)
    # A late epoch sample outside either phase must not be mistaken for in-window drift.
    ranges=[]
    intervals=rows(out/"intervals.csv")
    for job in d.JOBS:
        raw=rows(root/"runs"/(job+"-time.csv"))
        index={r["start"]:i for i,r in enumerate(raw)}
        for phase in ("returns","walk"):
            series=[r for r in intervals if r["job"]==job and r["phase"]==phase]
            start,end=(index[r["start"]] for r in (series[0],series[-1]))
            sample=raw[start:end+2]
            old.check(len(sample)==len(series)+1,"missing closing boundary")
            offsets=[int(r["epoch"])*1000000-int(r["start"]) for r in sample]
            ranges.append(dict(job=job,phase=phase,first=start,last=end,drift=max(offsets)-min(offsets),
                               idle=sum(int(r["idle"]) for r in series)))
    write({"anchors":ranges},out)
    # 305 compared only the original and slow-reader pairs. Include E as well.
    by={}
    with foot.gzip.open(root/"columns.csv.gz","rt",encoding="ascii") as f:
        for r in foot.csv.DictReader(f):by.setdefault(r["job"],{})[r["x"],r["z"]]=r["status"]
    a,b=by["E0"],by["E1"]
    common=a.keys()&b.keys()
    prior=rows(out/"locations.csv")
    prior.append(dict(pair="E",common=len(common),only_original=len(a)-len(common),
                      only_experiment=len(b)-len(common),different_stage=sum(a[k]!=b[k] for k in common)))
    write({"locations":prior},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"307")
    p.add_argument("--stopped",type=Path)
    a=p.parse_args()
    a.output.mkdir(exist_ok=True,parents=True)
    report(a.root,a.output,a.ref,a.stopped)
