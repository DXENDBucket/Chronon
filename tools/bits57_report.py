"""Reconstruct every query of three inventory histories from the requested writes."""
import argparse
import json
from pathlib import Path

import bits57_runs as b
import mask56_report as prev
from bits57_runs import lab,check
from mask56_report import read,old


def script():
    for order in range(3):
        yield order,0,"new",-1,0
        refs=0
        for d in range(1,28):
            slot=(d-1,27-d,(13*d)%27)[order]
            refs|=1<<slot
            lo=(refs&-refs).bit_length()-1
            hi=refs.bit_length()-1
            for op,k in [("write",slot),("low",lo),("high",hi)]:
                yield order,d,op,k,refs
                yield order,d,"empty" if op=="write" else op+"_empty",-1,refs
        yield order,0,"reset",-1,0


def predict(job):
    for order,d,op,k,refs in script():
        taken=int(k>=0)
        stock=(1<<k) if taken else 0
        skip=int((job=="zero57" and not refs) or (job=="bits57" and not taken))
        sim=0 if skip else k+1 if taken else 27
        reads=0
        if job=="bits57":
            reads=(refs&((2<<k)-1)).bit_count() if taken else d
        yield dict(order=order,depth=d,op=op,slot=k,refs=refs,stock=stock,reads=reads,skips=skip,sim=sim,
                   commits=taken,taken=taken,post_refs=refs,post_stock=0)


def verify(job,rows):
    for expected,actual in zip(predict(job),rows,strict=True):
        check(expected==actual,f"{job} {expected['op']} depth {expected['depth']} order {expected['order']}")


def coverage(rows):
    # The only additional valid shortcut in the 56 matrix is the tracked zero-count alias.
    for t in rows:
        if t["op"]=="zero":
            check(t["skip"]==1,"zero alias")
    prev.verify([dict(t,skip=0) if t["op"]=="zero" else t for t in rows],True)


def validate(root):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv" for j in b.JOBS])
    frozen=json.loads(b.FROZEN.read_text())
    check(meta["sources"]==b.sources() and meta["jobs"]==b.JOBS and meta["flags"]==lab.FLAGS
          and meta["properties"]==lab.PROPS and meta["java"].split()==frozen["java"].split()
          and meta["jars"]["A"]==frozen["jars"]["A"] and len(set(meta["jars"].values()))==6,"probes")
    b.ref.check_reference(path/"old57.csv")
    coverage(read(path/"cases57.csv"))
    data={j:read(path/(j+".csv")) for j in b.JOBS[:3]}
    for j,rows in data.items():
        verify(j,rows)
    return data


def stats(rows):
    return dict(queries=len(rows),**{k:sum(t[k] for t in rows) for k in ("skips","sim","commits","reads","taken")})


def report(root,out):
    data=validate(root)
    out.mkdir(exist_ok=True,parents=True)
    totals=[]
    detail=[]
    for j,rows in data.items():
        totals.append(dict(job=j,part="all",**stats(rows)))
        for taken in (0,1):
            group=[t for t in rows if t["taken"]==taken]
            kind="full" if taken else "empty"
            totals.append(dict(job=j,part=kind,**stats(group)))
            for d in range(1,28):
                subset=[t for t in group if t["depth"]==d]
                detail.append(dict(job=j,part=kind,depth=d,**stats(subset)))
    old.write(out,"summary",totals)
    old.write(out,"depth",detail)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
