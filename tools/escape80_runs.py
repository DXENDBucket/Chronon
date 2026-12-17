"""Collect the isolated Escape80 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/80"
JAVA=EXP/"Escape80.java"
DRIVER=Path(__file__)
EXTRA=[EXP.parent/"71/Line71.java",EXP.parent/"75/Packed75.java"]

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=EXTRA))
