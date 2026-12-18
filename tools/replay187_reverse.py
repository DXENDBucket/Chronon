"""Complete the six process orderings without modifying the initial benchmark driver."""
import argparse
from pathlib import Path
from unittest.mock import patch

import replay187_runs as first

JOBS=[str(i)+name for i,seq in enumerate(("FIS","SFI","ISF"),3) for name in seq]


def sources():
    p=Path(__file__)
    return first.sources()|{p.relative_to(first.lab.ROOT).as_posix():first.lab.digest(p)}


def run(out):
    inputs=sources()
    with patch.multiple(first,JOBS=JOBS,sources=lambda:inputs):
        first.run(out)
    if inputs!=sources():
        raise ValueError("sources changed during reverse runs")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
