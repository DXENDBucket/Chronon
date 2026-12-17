"""Collect the isolated Scatter77 model."""
from pathlib import Path

import member63_runs as m
from member63_runs import check,lab

EXP=lab.ROOT/"experiments/77"
JAVA=EXP/"Scatter77.java"
DRIVER=Path(__file__)
EXTRA=[EXP.parent/"71/Line71.java",EXP.parent/"75/Packed75.java",EXP.parent/"76/Stripe76.java"]

if __name__=="__main__":
    m.runner(lambda out:m.collect(out,JAVA,[DRIVER],extra=EXTRA))
