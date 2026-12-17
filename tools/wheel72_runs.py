"""Collect the isolated Wheel72 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/72"
JAVA=EXP/"Wheel72.java"
DRIVER=Path(__file__)
CORE=EXP.parent/"71/Line71.java"
EXTRA=[CORE]

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=EXTRA))
