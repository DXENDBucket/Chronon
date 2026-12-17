"""Measure calls visible to a neighboring mod and simultaneous powered hopper transfers."""
import argparse
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from guard49_contract import EXP, build, environment, lab, h

TEST=EXP/"Observe49.java"


def run(out):
    environment()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        jars={k:build(tmp,k) for k in "AB"}
        with patch.object(h,"TEST",TEST):
            probe=h.compile_jar(tmp/"probe","probe",jars["A"])
        for mode,jar in jars.items():
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                h.execute(Path(work),jar,probe,h.SNAP,1,10,mode,out)
        meta=dict(driver=lab.digest(TEST),probe=lab.digest(probe),files=lab.manifest(out),
                  jars={k:lab.digest(j) for k,j in jars.items()})
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
