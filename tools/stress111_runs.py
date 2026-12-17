"""Run the metered multi-stack protocol from independent snapshots."""
import argparse
from pathlib import Path
import batch107_runs as base
from batch107_runs import lab,bench

EXP=lab.ROOT/"experiments/111"
JOBS={f"{i}A111{n}":(n,1,-58) for i,order in enumerate(
    ((61440,71680,76800),(71680,76800,61440),(76800,61440,71680))) for n in order}


def sources():
    return base.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    base.collect(parser.parse_args().output,JOBS,sources())
