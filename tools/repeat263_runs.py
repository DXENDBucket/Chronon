"""Predeclare an additional E/B pair after the midnight client log rotation."""
from pathlib import Path
import empty263_runs as d

JOBS=["3EM","3BM"]


def sources():
    return d.sources()|{Path(__file__).relative_to(d.lab.ROOT).as_posix():d.lab.digest(Path(__file__))}


if __name__=="__main__":
    d.base.collect(d.base.args(JOBS),JOBS,sources,d.instrument,d.sample)
