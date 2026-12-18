"""Require the same real callback inventories even at the last withdrawal of each stack."""
import gzip
import json
from unittest.mock import patch
import last153_runs as d
import series149_report as previous
from series149_report import nbt,history,prior,check,write,cli


def check_work(rows,c,job,chunks,*,series=True,capture=False):
    dense=int(job.endswith("C"))
    check(all(r["dense"]==dense for r in rows),"backend")
    if dense:
        check(all(not r["drained"] or r["moved"]==r["drained"]==c[0] for r in rows),"final transfer")
    record=previous.verify(rows,c,job,chunks,capture,strategy=int(series or dense),last=bool(dense))
    return dict(**record,**{k:sum(r[k] for r in rows) for k in ("scans","synced","drained")})


def report(root,out):
    path=root/"boundary"
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(set(meta["boundary"])=={j+".dat" for j in d.JOBS} and d.lab.manifest(path)==meta["boundary"],"files")
    ref=nbt.compound(gzip.decompress((d.prior.EXP/"boundary/0A149P.dat").read_bytes()))
    work=[]
    obs=[]
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            work.append(check_work(rows,c,j,16,capture=True))
            tag=nbt.compound(gzip.decompress((path/(j+".dat")).read_bytes()))
            obs.extend(dict(job=j,**o) for o in previous.boundaries(tag))
            check(tag==ref,"different saved NBT")
    write(dict(work=work,observations=obs),out)


if __name__=="__main__":
    cli(report)
