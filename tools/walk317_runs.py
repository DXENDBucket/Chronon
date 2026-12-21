"""Reopen the first pair after the one-tick building trial. Inspect all four old positions."""
import argparse
from pathlib import Path
from unittest.mock import patch
import walk293_runs as old
import rush316_runs as d
from revision290_report import mask
from walk293_runs import lab,qa_pointer

EXP=lab.ROOT/"experiments/317"
JOBS={"A0":"0BM","A1":"1BM"}
original=old.sources
SLOTS=(3,4,5,7)


def sources():
    return original()|d.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f)
                                   for f in (Path(__file__),EXP/"Plan.md")}


def confirm(s,i,expected):
    x=512*i
    s.sync(f"tp ChrononTwo {x+10}.5 -60 3.5 0 39")
    conditions=f"if loaded {x+11} -60 3"
    for z in (*SLOTS,6):
        block="stone_bricks" if expected&(1<<(z-3)) else "air"
        conditions+=f" if block {x+11} -60 {z} minecraft:{block}"
    old.ready(s,conditions,f"RETURN_{i}_{expected}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25317)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"JOBS",JOBS),patch.object(old,"sources",sources),patch.object(
            old,"confirm",confirm),patch.object(old,"mask",lambda data:mask(data,SLOTS)):
        old.run(parser.parse_args())
