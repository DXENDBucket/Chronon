"""Collect the isolated Bursts73 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/73"
JAVA=EXP/"Bursts73.java"
DRIVER=Path(__file__)
CORE=EXP.parent/"71/Line71.java"
EXTRA=[CORE,EXP.parent/"72/Wheel72.java"]

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=EXTRA))
