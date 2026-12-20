"""Check all normal restarts after removing the experimental client."""
import argparse
from pathlib import Path
from layer276_report import guard
import reopen278_runs as d
from return273_report import report,write


def verify(root,out,refs):
    report(root,out,runner=d,refs=dict(zip(range(275,278),refs,strict=True)))
    write({"guard":[guard(root/"runs",j,name) for j in d.JOBS for name in d.NAMES]},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--refs",type=Path,nargs=3,default=[d.EXP.parent/str(n) for n in range(275,278)])
    args=p.parse_args()
    verify(args.root,args.output,args.refs)
