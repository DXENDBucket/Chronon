"""Repeat the #293 walk and cold storage audit on untouched #297 stopped worlds."""
import argparse
from pathlib import Path
from unittest.mock import patch
import release297_runs as stage
import walk293_runs as old
from walk293_runs import JOBS,lab,qa_pointer


EXP=lab.ROOT/"experiments/298"
previous=old.sources


def sources():
    return previous()|stage.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                   for p in (Path(__file__),EXP/"Plan.md")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25298)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"sources",sources):
        old.run(parser.parse_args())
