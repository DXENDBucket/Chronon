"""Replay stock server walking and saved edits against the first pair of #329."""
from pathlib import Path
from unittest.mock import patch
import argparse
import walk330_runs as d
import walk320_report as w

def report(root,out,ref):
    with patch.object(w.d,"sources",return_value=d.sources()):
        w.report(root,out,ref)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"329")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report(args.root,args.output,args.ref)
