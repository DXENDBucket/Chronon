"""Check the exact 149 callback witness and newly captured midway refill positions."""
import gzip
import json
from unittest.mock import patch

import supply165_runs as d
import series149_report as old
from series149_report import check,inventory,nbt,history,prior,write,cli


def compare(tag,ref,arm):
    extra=[]
    core=dict(tag)
    for partial in range(1+(arm!="C")):
        for offset in (-1,0,1):
            k=f"supply_{partial}_{offset}".encode()
            check(k in core,"supply witness")
            kind,record=core.pop(k)
            units=0 if partial and offset==1 else 64
            check(kind==10 and inventory(record)==({0:("minecraft:cobblestone",64)} if units else {}),
                  "supply contents")
            extra.append(dict(partial=partial,offset=offset,units=units))
    check(core==ref,"different raw callback data")
    return extra,list(old.boundaries(core))


def read(path):
    return nbt.compound(gzip.decompress(path.read_bytes()))


def report(root,out):
    meta=json.loads((root/"runs/manifest.json").read_text())
    path=root/"boundary"
    check(set(meta["boundary"])=={j+".dat" for j in d.JOBS} and d.lab.manifest(path)==meta["boundary"],"files")
    ref=read(old.d.EXP/"boundary/0A149P.dat")
    result=dict(work=[],observations=[],supply=[])
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            check(chr(rows[0]["arm165"])==j[-1],"wrong arm")
            work=old.verify(rows,c,j,16,True,strategy=1,last=True)
            extra,obs=compare(read(path/(j+".dat")),ref,j[-1])
            result["work"].append(dict(**work,**{k:sum(r[k] for r in rows) for k in
                ("scans","synced","drained","offers","logical165","supply_marks","created","cleared","probes165")}))
            result["observations"].extend(dict(job=j,**r) for r in obs)
            result["supply"].extend(dict(job=j,**r) for r in extra)
    write(result,out)


if __name__=="__main__":
    cli(report)
