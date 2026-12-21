"""Recheck pre- and post-walk positions, saved sites, players and factory inventory."""
import argparse
from pathlib import Path
from unittest.mock import patch
import rejoin298_runs as d
import walk293_report as old


def verify(root,out,ref):
    with patch.object(old.d,"sources",d.sources):
        old.verify(root,out,ref)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"297")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    verify(args.root,args.output,args.ref)
