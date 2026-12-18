"""Repeat both paths at 32 and 48 chunks, then extend the same layout to 64 chunks."""
import argparse
from pathlib import Path
from unittest.mock import patch

import mutate166_runs as previous
from mutate166_runs import lab,change,wide,route,hashes
from supply165_runs import batch

EXP=lab.ROOT/"experiments/167"
COUNTS=(32,48,64)


class Trial:
    def __init__(self,chunks):
        change.check(chunks in COUNTS,"shape")
        self.CHUNKS=chunks
        order="CP" if chunks==48 else "PC"
        self.JOBS={f"{chunks}A167{arm}":(chunks*64*76,2,-58) for arm in order}

    def LAYOUT(self):
        n=self.CHUNKS
        return patch.multiple(wide,CZ=n//4,CHUNKS=n,PLANE=n*64)

    def sources(self):
        return previous.sources()|hashes(Path(__file__))

    def bench(self,c,arm):
        with self.LAYOUT():
            return previous.bench(c,arm)

    def build(self,tmp,a,code):
        with self.LAYOUT():
            return previous.build(tmp,a,code)

    def annotate(self,rows,c):
        return change.checked(rows,c,self.CHUNKS)

    route=staticmethod(route)

    def run(self,out):
        with self.LAYOUT(),wide.layout():
            wide.prev.run(out,self)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--chunks",type=int,choices=COUNTS)
    args=parser.parse_args()
    for n in ((args.chunks,) if args.chunks else COUNTS):
        Trial(n).run(args.output/str(n)/"runs")
