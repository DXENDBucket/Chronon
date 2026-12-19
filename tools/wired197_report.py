"""Validate two real survival traces separately, then compare commits and restored inventory."""
import csv
import json
import tempfile
from unittest.mock import patch
from pathlib import Path

import buildable194_report as ref
import wired197_runs as d
from buildable194_report import cli,check,write


def committed(rows):
    return [{k:r[k] for k in ("job","port","line","give","take","coal","cobble","slate","kiln",
                               "mill","bricks","slateBricks")} for r in rows if int(r["give"])>0 or int(r["take"])>0]


def report(root,out):
    before=d.prior.EXP
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        a,b=tmp/"old",tmp/"new"
        ref.report(before,a)
        sources=d.sources()
        with patch.object(d.prior,"sources",lambda:sources):
            ref.report(root,b)
        aa,bb=[json.loads((x/"runs/manifest.json").read_text())["server"] for x in (before,root)]
        check(aa.keys()==bb.keys() and [k for k in aa if aa[k]!=bb[k]]==["chronon.jar"],"runtime delta")
        check((a/"stock.csv").read_bytes()==(b/"stock.csv").read_bytes(),"disk delta")
        for j in ("play","resume"):
            check(ref.ledger(before/f"runs/{j}.dat")==ref.ledger(root/f"runs/{j}.dat"),"ledger delta")
        def read(p):
            with p.open(encoding="utf8") as f:
                return list(csv.DictReader(f))
        x,y=[committed(read(p/"attempts.csv")) for p in (a,b)]
        check(len(y)==6 and x==y,"ordered commit delta")
        write({"commits":y},out)
        for name in ("stock.csv","attempts.csv"):
            (out/name).write_bytes((b/name).read_bytes())


if __name__=="__main__":
    cli(report)
