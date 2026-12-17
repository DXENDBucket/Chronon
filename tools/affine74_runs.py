"""Collect the isolated Affine74 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/74"
JAVA=EXP/"Affine74.java"
DRIVER=Path(__file__)


if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER]))
