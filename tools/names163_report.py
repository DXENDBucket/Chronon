"""All positions, both per-position names and a deliberate return to native encoding."""
import gzip
import json
from unittest.mock import patch
import names163_runs as d
from packed157_report import nbt,integer,check,decode,CUTS,history,prior,write,cli


def names(tag,k):
    values={}
    for e in tag[1][1]:
        p=tuple(integer(e,b) for b in (b"x",b"y",b"z"))
        if b"CustomName" in e:
            typ,data=e[b"CustomName"]
            check(typ==8,"name type")
            value=json.loads(data)
            values[p]=value["text"] if isinstance(value,dict) else value
    expected={(0,4,0):"First",(6,4,2):"Second"} if k in (16,504,512,528) else {}
    check(values==expected,"names")
    return len(values)


def report(root,out):
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(d.lab.manifest(root/"boundary")==meta["boundary"],"boundary")
    with patch.object(d.batch,"annotate",d.annotate):
        (j,c,rows,clock,enc,gc,_),=history.read(root,prior.driver(d))
    history.overlay(rows,enc,list(history.clocks(clock,gc)))
    saved=nbt.compound(gzip.decompress((root/f"boundary/{j}.dat").read_bytes()))
    check(len(saved)==len(CUTS),"snapshots")
    count=0
    views=[]
    for r in rows:
        k=r["step"]
        p=r["packed"]
        count+=p
        check(r["wire"]==r["meter"]==1 and r["fallback"]==int(k==512) and
              r["probes"]==int(k in CUTS) and p+r["fallback"]==r["cuts"]==r["encodes"]+r["probes"] and
              r["compared"]==r["records"]==256*p and r["decodes"]==count and
              r["different"]==r["exceptions"]==2*int(k in (16,504,528)) and
              r["exports"]==65*p+r["exceptions"]+64*r["fallback"],"exception route")
        if k in CUTS:
            t=saved[f"k{k}".encode()]
            views.append(dict(**decode(t,k),names=names(t,k),exceptions=r["exceptions"],fallback=r["fallback"]))
    result={key:sum(t[key] for t in rows) for key in ("made","attempts","checks","views","encodes","probes",
            "cuts","packed","fallback","records","compared","different","exceptions","payload")}
    write(dict(witness=views,checks=[result]),out)


if __name__=="__main__":
    cli(report)
