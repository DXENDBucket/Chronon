"""Extend past 48 chunks at the same fixed heap, depth, two-stack supply and event density."""
import argparse
from pathlib import Path
from unittest.mock import patch
import scale160_runs as prev
from scale160_runs import old,wire,batch,lab,checked

EXP=lab.ROOT/"experiments/161"
CZ=14
CHUNKS=4*CZ
PLANE=64*CHUNKS
JOBS={f"{i}A161C":(PLANE*h,2,-58) for i,h in enumerate((66,72,76))}


def layout():
    return patch.multiple(old,CZ=CZ,CHUNKS=CHUNKS,PLANE=PLANE)


def sources():
    return prev.sources()|wire.hashes(Path(__file__))


def bench(c,arm):
    with layout():
        return wire.enable(old.bench(c,"C"),CHUNKS,arm)


def annotate(rows,c):
    return checked(rows,c,CHUNKS)


def build(tmp,a,code):
    with layout():
        return prev.build(tmp,a,code)


if __name__=="__main__":
    import sys
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with layout():
        prev.run(parser.parse_args().output,sys.modules[__name__])
