"""Same planes as 154. U is the stock tag tree without the extra per-cut clocks."""
import argparse
from pathlib import Path
from unittest.mock import patch

import packed157_runs as wire
import stream154_runs as old
from packed157_runs import lab,batch,checked
from stream154_runs import CHUNKS,high

EXP=lab.ROOT/"experiments/158"
JOBS={f"{i}A158{a}":(155648,2,-58) for i,order in enumerate(("UPC","CUP","PCU")) for a in order}


def sources():
    return wire.sources()|old.sources()|wire.hashes(Path(__file__))


def bench(c,arm):
    return wire.enable(old.bench(c,"C"),CHUNKS,arm)


def build(tmp,a,code):
    return wire.adapt(tmp,a,code,old.build)


def annotate(rows,c):
    return checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(batch,plan=high.wide.plan,annotate=annotate):
        high.cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
