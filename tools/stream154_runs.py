"""Compare the ordered host transition (150C) to prefix read views including the last withdrawal."""
import argparse
from pathlib import Path
from unittest.mock import patch

import series150_runs as old
import last153_runs as last
from last153_runs import lab,batch,stream
from series150_runs import CHUNKS,high

EXP=lab.ROOT/"experiments/154"
JOBS={f"{i}A154{a}":(155648,2,-58) for i,plan in enumerate(("PC","CP","PC")) for a in plan}


def sources():
    return last.sources()|old.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(c,arm):
    return stream.variant(old.bench(c,"C"),arm=="C")


def build(tmp,a,code):
    def views(folder,jar,src):
        return stream.adapt(folder,jar,src,old.build)
    return last.adapt(tmp,a,code,views)


def annotate(rows,c):
    return last.checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(batch,plan=high.wide.plan,annotate=annotate):
        high.cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
