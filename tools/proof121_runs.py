"""Head-to-head confirmation with the exact original and selected research jars."""
import argparse
from pathlib import Path
from unittest.mock import patch
import off92_runs as old
import unit106_runs as current
from unit106_runs import lab,h,f,check,SIZES,plan

EXP=lab.ROOT/"experiments/121"
JOBS=[f"{i}A121{k}" for i,order in enumerate(("PC","CP","PC")) for k in order]


def sources():
    files=[Path(__file__),old.EXP/"runs/manifest.json",current.EXP/"runs/manifest.json"]
    return current.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def hashes():
    return current.hashes() | {"P":old.hashes()["P"]}


def build(tmp,a,arm):
    return (current if arm=="C" else old).build(tmp,a,arm)


def annotated(rows,job):
    yield from (current if job[-1]=="C" else old).annotated(rows,job)


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
