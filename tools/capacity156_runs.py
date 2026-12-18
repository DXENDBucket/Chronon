"""Increase the number of active columns, keeping both stacks and the full event stream."""
import argparse
from pathlib import Path
from unittest.mock import patch

import stream154_runs as previous
from stream154_runs import lab,batch,high,last
from last153_runs import ref,check

EXP=lab.ROOT/"experiments/156"
wide=high.wide
CZ=12
CHUNKS=4*CZ
PLANE=64*CHUNKS
JOBS={f"{i}A156C":(h*PLANE,2,-58) for i,h in enumerate((48,64,76))}


def sources():
    return previous.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def rectangle():
    return patch.multiple(wide,CZ=CZ,CHUNKS=CHUNKS,PLANE=PLANE)


def plan(c):
    with rectangle():
        return wide.plan(c)


def bench(c,arm):
    check(arm=="C","only the certified stream")
    with rectangle():
        return ref.replace(previous.bench(c,arm),[("DEPTH149=64;",f"DEPTH149={CZ*8};")])


def build(tmp,a,code):
    dst=tmp/"broad"
    dst.mkdir()
    layout=ref.generated(dst,wide.WIDE,[("CX=4,CZ=8,COUNT",f"CX=4,CZ={CZ},COUNT"),
                                      ("Fixed 4 x 8",f"Fixed 4 x {CZ}")])
    with patch.object(wide,"WIDE",layout):
        return previous.build(tmp,a,code)


def annotate(rows,c):
    return last.checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(batch,plan=plan,annotate=annotate):
        high.cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
