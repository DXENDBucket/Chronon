"""Preserve all 48-chunk loads and alternate the new encoder against the tree in each layout."""
import argparse
from pathlib import Path
from unittest.mock import patch

import capacity156_runs as old
import packed157_runs as wire
from packed157_runs import lab,batch,checked

EXP=lab.ROOT/"experiments/160"
CHUNKS=old.CHUNKS
JOBS={f"{i}A160{a}":c for i,c in enumerate(old.JOBS.values()) for a in ("CP" if i%2 else "PC")}


def sources():
    return old.sources()|wire.sources()|wire.hashes(Path(__file__))


def bench(c,arm):
    return wire.enable(old.bench(c,"C"),CHUNKS,arm)


def build(tmp,a,code):
    return wire.adapt(tmp,a,code,old.build)


def annotate(rows,c):
    return checked(rows,c,CHUNKS)


def run(out,d):
    with patch.multiple(batch,plan=old.plan,annotate=d.annotate):
        old.high.cargo.collect(out,d.JOBS,d.sources,d.bench,d.build)


if __name__=="__main__":
    import sys
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output,sys.modules[__name__])
