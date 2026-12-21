"""Reopen the isolated 314 worlds with ordinary network delivery and verify a new placement."""
import argparse
from pathlib import Path
from unittest.mock import patch
import return315_runs as d
import revisit312_report as replay


def report(root,out,ref,stopped=None):
    with patch.object(replay,"d",d):replay.report(root,out,ref,stopped)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"314")
    p.add_argument("--stopped",type=Path)
    a=p.parse_args()
    a.output.mkdir(exist_ok=True,parents=True)
    report(a.root,a.output,a.ref,a.stopped)
