"""The unchanged full production workload with 24 stacks. Keep both complete shutdown regions."""
import argparse
from pathlib import Path

import group142_runs as short
from group142_runs import lab,bench,build

EXP=lab.ROOT/"experiments/145"
JOBS={f"0A145{k}":(61440,24,5) for k in "CP"}


def sources():
    return short.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    short.old.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
