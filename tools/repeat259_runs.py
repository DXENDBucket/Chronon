"""Two more cyclic orders of the exact normal #257 schedule."""
import argparse
from pathlib import Path
from unittest.mock import patch

import fixed257_runs as d
from fixed257_runs import lab

EXP=lab.ROOT/"experiments/259"
SCHEDULE=[(k,arm) for k,n in (("second",1),("third",2))
          for arm in d.r.ARMS[n:]+d.r.ARMS[:n]]+[("lease","burst")]
ORIGINAL=d.sources


def sources():
    return ORIGINAL()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                       for p in (Path(__file__),EXP/"Plan.md")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","source"):parser.add_argument(name,type=Path)
    parser.add_argument("--new-hold",action="store_true")
    parser.add_argument("--port",type=int,default=25259)
    with patch.object(d,"sources",sources),patch.object(d,"SCHEDULE",SCHEDULE):
        d.run(parser.parse_args())
