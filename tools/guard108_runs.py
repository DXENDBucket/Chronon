"""Run the metered multi-stack protocol from independent snapshots."""
import argparse
from pathlib import Path
import batch107_runs as base
from batch107_runs import lab,bench

EXP=lab.ROOT/"experiments/108"
JOBS={"0A108C":(61440,24,5)}


def sources():
    return base.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    base.collect(parser.parse_args().output,JOBS,sources())
