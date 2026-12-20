"""Check both player inventories and server-held physical and native state across restart."""
from pathlib import Path
import argparse
from layer276_report import guard
from return273_report import report,write
import reopen284_runs as d


def verify(root,out,ref):
    report(root,out,runner=d,refs={283:ref})
    write({"guard":[guard(root/"runs",j,name) for j in d.JOBS for name in d.NAMES]},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"283")
    args=p.parse_args()
    verify(args.root,args.output,args.ref)
