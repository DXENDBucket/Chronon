"""Diagnostic only: observe the same forced world before constructing any production stations."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch
import off92_runs as old
from off92_runs import lab,ref,check,f,h

EXP=lab.ROOT/"experiments/119"
JOBS=[f"{i}A119P" for i in range(3)]
SIZES=(0,)
original=old.bench


def bench(arm):
    return ref.replace(original("P"),[("phase.n>live","phase.n>=live")])


def plan(job):
    return [("empty",0,121,521)]


def sources():
    return old.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def hashes():
    return old.hashes() | {"P":hashlib.sha256(bench("P").encode()).hexdigest()}


def annotated(rows,job):
    check(len(rows)==521,"timeline")
    for i,r in enumerate(rows):
        check((r["phase"],r["t"],r["tick"])==("empty",i-121,i+60) and
              all(r[k]==0 for k in ("added","made","attempts","signals","calls")) and
              r["order"]==1 and r["cpu1"]>=r["cpu0"]>=0 and r["wall_ns"]>=r["blocks_ns"]>=0
              and r["levels"]>=1,"empty")
        if i:
            check(r["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"time")
        yield dict(r,step=i,size=0,pending=0)


def run(out):
    jar=None

    def build(tmp,a,arm):
        nonlocal jar
        if jar is None:
            with patch.object(old,"bench",bench):
                jar=old.build(tmp,a,"P")
        return jar

    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,build=build,sources=sources,hashes=hashes):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
