"""Restore complete stopped #283 worlds under ordinary storage and client settings."""
from pathlib import Path
import argparse
from unittest.mock import patch
import flight283_runs as source
import reopen278_runs as core
from reopen278_runs import lab,NAMES

EXP=lab.ROOT/"experiments/284"
JOBS={"F0":(283,"0BM"),"F1":(283,"1BM"),"U0":(283,"6BM"),"U1":(283,"7BM")}
original=core.sources


def sources():
    return original()|source.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
           for p in (Path(__file__),Path(core.__file__),EXP/"Plan.md")}


def run(args):
    # The archived #278 reader indexes inputs by round minus 275.
    args.inputs={283-275:args.input}
    with patch.multiple(core,JOBS=JOBS,sources=sources):
        core.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):p.add_argument(arg,type=Path)
    p.add_argument("--port",type=int,default=25284)
    run(p.parse_args())
