"""Collect the isolated Probe71 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/71"
JAVA=EXP/"Probe71.java"
DRIVER=Path(__file__)
CORE=EXP/"Line71.java"

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=[CORE]))
