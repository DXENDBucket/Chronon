"""Reopen the #329 pair on the stock depot while retaining #320's passive observer."""
import argparse
from pathlib import Path
from unittest.mock import patch
import walk320_runs as w
import direct329_runs as trial
from walk320_runs import lab,old,qa_pointer,JOBS

EXP=lab.ROOT/"experiments/330"

def sources():
    return w.sources()|trial.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),EXP/"Plan.md")}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):p.add_argument(arg,type=Path)
    p.add_argument("--port",type=int,default=25330)
    p.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"JOBS",JOBS),patch.object(old,"sources",sources),patch.object(
            old,"confirm",w.prev.confirm),patch.object(old,"mask",lambda raw:w.prev.mask(raw,w.prev.SLOTS)),patch.object(
            old,"trial",w.observe):
        old.run(p.parse_args())
