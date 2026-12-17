"""Three histories of actual production, preserving the timing jars and target ticks of round 50."""
import argparse
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import history50_runs as base
import history50_jfr as jit
import history50_save as save
from history50_runs import check,lab

EXP=lab.ROOT/"experiments/51"
# Pair adjacent A/B. The reversals balance average launch position and direction.
_FIRST=("AI","BI","BS","AS","AF","BF")
_SECOND=("AS","BS","BF","AF","BI","AI")
ORDERS=(_FIRST,_SECOND,_FIRST[::-1],_SECOND[::-1])
PREFIX={"I":("idle",0),"S":("small",64),"F":("busy",4096)}
PROBES={"runs":base,"jfr":jit,"save":save}
JOBS={"runs":[f"m{i}{k}" for i,row in enumerate(ORDERS) for k in row],
      "jfr":["j51BS","j51AS"],"save":["s51AS","s51BS"]}
original_sources=base.sources


def plan(job):
    check(job[-2:] in _FIRST,"condition")
    return [(*PREFIX[job[-1]],128,224),*base.SUFFIX]


def sources():
    return original_sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


@contextmanager
def settings(kind):
    # Override the input plan and process labels only. All collectors are frozen at experiment 50.
    module=PROBES[kind]
    with patch.object(base,"ORDERS",ORDERS),patch.object(base,"plan",plan), \
         patch.object(base,"sources",sources),patch.object(module,"JOBS",JOBS[kind]):
        yield module


def run(root,kind):
    with settings(kind) as module:
        module.run(root/kind)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--kind",choices=PROBES)
    args=parser.parse_args()
    for kind in ([args.kind] if args.kind else PROBES):
        run(args.root,kind)
