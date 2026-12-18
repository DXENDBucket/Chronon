"""Re-evaluate 147C against the transition verified by 149. Both retain the same read witnesses."""
import argparse
from pathlib import Path
from unittest.mock import patch

import series149_runs as prior
from series149_runs import batch,high,lab

EXP=lab.ROOT/"experiments/150"
JOBS={j.replace("147","150"):c for j,c in high.JOBS.items()}
CHUNKS=32


def sources():
    return prior.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(c,arm):
    return prior.variant(high.bench(c,"C"),arm,64)


def build(tmp,a,code):
    return prior.adapt(tmp,a,code,high.build)


def annotate(rows,c):
    return prior.annotate(rows,c,high.wide.annotate,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(batch,plan=high.wide.plan,annotate=annotate):
        high.cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
