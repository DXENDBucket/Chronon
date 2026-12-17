"""Follow the native full-slot proof through 24 actual stacks and two natural saves."""
import argparse
from pathlib import Path
import guard108_runs as prior
import reload118_runs as hint
from guard108_runs import lab,base

EXP=lab.ROOT/"experiments/122"
JOBS={"0A122C":(61440,24,5)}


def sources():
    paths=(Path(__file__),prior.EXP/"runs/manifest.json",hint.EXP/"runs/manifest.json")
    return prior.sources() | hint.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in paths}


def bench(c):
    return base.ref.replace(base.bench(c),[
        ("long approval=","Prefix118.enabled=true; long approval="),
        ("Term95.turns=0;","Term95.turns=0; Prefix118.reset();"),
        ("completed,failed\\n","completed,failed,prefix,slots\\n"),
        ("Writes107.failed.get()}","Writes107.failed.get(),Prefix118.reads,Prefix118.skips}") ])


def build(tmp,a,code):
    with hint.include():
        return base.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    base.collect(parser.parse_args().output,JOBS,sources(),bench,build)
