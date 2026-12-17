"""Use the build height below the first tested floor, with the same 16 forced chunks."""
import argparse
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import frontier69_runs as f
from frontier69_runs import lab,s,ref,h,check

EXP=lab.ROOT/"experiments/81"
SIZES=(61440,71680,77824)
JOBS=[f"{i}A81{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
original_bench=f.bench
original_sources=f.sources


def sources():
    return original_sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(arm):
    return ref.replace(original_bench(arm),[("N=64512","N=77824"),("5+5*(i/1024)","-58+5*(i/1024)")])


@lru_cache(None)
def order(n):
    x=1
    for i in range(n):
        pos=(2*(i%32)<<38)|(2*(i//32%32)<<12)|((-58+5*(i//1024))&4095)
        x=(31*(31*x+pos)+pos)%(1<<64)
    return x if x<1<<63 else x-(1<<64)


def bind():
    return patch.multiple(f,SIZES=SIZES,JOBS=JOBS,bench=bench,sources=sources)


def run(out):
    with bind(),patch.object(s,"order",order):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
