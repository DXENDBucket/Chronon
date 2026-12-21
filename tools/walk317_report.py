"""Require the extra physical inputs and their exact locations after both shutdowns."""
import argparse
from pathlib import Path
from unittest.mock import patch
import walk317_runs as d
import walk293_report as old


def report(root,out,ref):
    inputs=d.sources()
    with patch.object(old.d,"JOBS",d.JOBS),patch.object(old.d,"sources",return_value=inputs):
        old.verify(root,out,ref,slots=d.SLOTS,supply=28)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"316")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    report(args.root,args.output,args.ref)
