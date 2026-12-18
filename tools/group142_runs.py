"""Paired one-stack comparison of physical output and a single prefix frontier."""
import argparse
from pathlib import Path

import borrow141_runs as old
from borrow141_runs import lab,cargo,build

EXP=lab.ROOT/"experiments/142"
JOBS={f"{i}A142{k}":(61440,1,5) for i,order in enumerate(("PC","CP","PC")) for k in order}


def sources():
    return old.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(c,arm):
    return old.bench(c,arm,False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
