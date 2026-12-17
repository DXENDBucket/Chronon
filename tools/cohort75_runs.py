"""Collect the isolated Validate75 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/75"
JAVA=EXP/"Validate75.java"
DRIVER=Path(__file__)
EXTRA=[EXP.parent/"71/Line71.java",EXP/"Packed75.java"]

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=EXTRA))
