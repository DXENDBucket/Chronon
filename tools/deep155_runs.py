"""Against 145C, keep all 24 real refills including the initial supply. Retain shutdown records."""
import argparse
from pathlib import Path
from unittest.mock import patch
import last153_runs as last
from last153_runs import stream,prior,lab,batch

EXP=lab.ROOT/"experiments/155"
CHUNKS=16
JOBS={f"0A155{k}":(61440,24,5) for k in "PC"}


def sources():
    return last.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(c,arm):
    return stream.variant(prior.variant(prior.small.bench(c,"C",False),arm,32),arm=="C")


def build(tmp,a,code):
    def views(folder,jar,src):
        return stream.adapt(folder,jar,src,prior.build)
    return last.adapt(tmp,a,code,views)


def annotate(rows,c):
    return last.checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
