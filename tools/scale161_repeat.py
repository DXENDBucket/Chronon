"""Recheck the expensive 76-layer deliveries in reverse order, then repeat the top load."""
import argparse
from pathlib import Path
import scale161_runs as d
from scale161_runs import annotate,bench,build

JOBS={f"{i}B161C":(d.PLANE*h,2,-58) for i,h in enumerate((76,72,76))}


def sources():
    return d.sources()|d.wire.hashes(Path(__file__))


if __name__=="__main__":
    import sys
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with d.layout():
        d.prev.run(parser.parse_args().output,sys.modules[__name__])
