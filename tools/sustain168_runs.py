"""Keep the full deep159 path. Pay all twenty-three refills and read every final slot."""
import argparse
from pathlib import Path
from unittest.mock import patch

import deep159_runs as deep
import supply165_runs as change
from supply165_runs import lab,batch,hashes

EXP=lab.ROOT/"experiments/168"
JOBS={f"0A168{a}":(61440,24,5) for a in "CP"}
CHUNKS=16


def sources():
    return deep.sources()|change.sources()|hashes(Path(__file__))


def route(j,k):
    return True


def bench(c,arm):
    return change.enable(deep.bench(c,"C"),arm)


def build(tmp,a,code):
    return change.adapt(tmp,a,code,deep.build)


def annotate(rows,c):
    return change.checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        deep.small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
