"""Compare the host API, ordered native offers and a range under identical clocks."""
import argparse
from pathlib import Path
import sys

import scale161_runs as wide
import supply165_runs as change
from supply165_runs import lab,batch,hashes

EXP=lab.ROOT/"experiments/166"
CHUNKS=wide.CHUNKS
LAYOUT=wide.layout
JOBS={f"{i}A166{a}":(272384,2,-58) for i,order in enumerate(("OPHEC","CEHPO","HOCPE")) for a in order}


def sources():
    return wide.sources()|change.sources()|hashes(Path(__file__))


def bench(c,arm):
    return change.enable(wide.bench(c,"C"),arm)


def build(tmp,a,code):
    return change.adapt(tmp,a,code,wide.build)


def annotate(rows,c):
    return change.checked(rows,c,CHUNKS)


def route(j,k):
    return True


def run(exp):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with exp.LAYOUT():
        wide.prev.run(parser.parse_args().output,exp)


if __name__=="__main__":
    run(sys.modules[__name__])
