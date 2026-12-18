"""Verify all event snapshots against scalar inventory and the physical reference."""
import gzip
import json
from unittest.mock import patch

import stream152_runs as d
from series149_report import history,prior,nbt,check,write,cli,verify,boundaries


def audit(job,c,rows):
    n,stacks,_=c
    enabled=int(job.endswith("C"))
    for r in rows:
        k=r["step"]
        check(r["dense"]==enabled and r["scans"]==int(enabled and
            (k==16 or 0<k<stacks*512 and k%512==0)),"admission "+str(k))
        check(r["drained"]==n*int(enabled and k%512==504) and
              r["synced"]>=r["drained"] and (enabled or r["synced"]==0),"return "+str(k))
        if enabled and r["moved"]:
            check(r["synced"]>=14,"actual observer reads")
    return dict(job=job,**{k:sum(r[k] for r in rows) for k in ("scans","drained","synced","moved")})


def report(root,out):
    path=root/"boundary"
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(set(meta["boundary"])=={j+".dat" for j in d.JOBS} and d.lab.manifest(path)==meta["boundary"],"cuts")
    result=[]
    counts=[]
    costs=[]
    physical=d.prior.EXP/"boundary/0A149P.dat"
    reference=nbt.compound(gzip.decompress(physical.read_bytes()))
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            counts.append(verify(rows,c,j,16,True))
            costs.append(audit(j,c,rows))
            current=nbt.compound(gzip.decompress((path/(j+".dat")).read_bytes()))
            result.extend(dict(job=j,**line) for line in boundaries(current))
            check(current==reference,"different saved NBT")
    write(dict(observations=result,work=counts,access=costs),out)


if __name__=="__main__":
    cli(report)
