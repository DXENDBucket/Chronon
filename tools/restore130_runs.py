"""Same 120 clock groups. Expand them all before the first delivery vs just before each group."""
import argparse
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import clock126_runs as clock
from clock126_runs import drift,lab,interval,plan,annotated,hashes

EXP=lab.ROOT/"experiments/130"
JOBS=[f"{i}A130L{arm}" for i,order in enumerate(("PC","CP","PC")) for arm in order]


def sources():
    return clock.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def variant(job):
    return "all" if job.endswith("P") else "local"


def eager(folder):
    files=interval.generate(folder,False)
    # All groups are closed and identically phased before this step. Write only the prior tick's
    # fields. Never advance a later group, fire a callback or change its position in the list here.
    wide=interval.ref.generated(folder,interval.PHASE,[
        ("if (t!=through[g]+1 || t-origin[g]>=8) {",
         """if (t==through[g]+1 && t-origin[g]==8) {
            if (g!=0 || live!=valid.length) throw new AssertionError("not aligned");
            for (int i=0;i<valid.length;i++) {
                if (!valid[i] || through[i]!=through[0] || origin[i]!=origin[0])
                    throw new AssertionError("different clock");
                expand(i);
            }
            if (live!=0) throw new AssertionError("left over");
            return false;
        }
        if (t!=through[g]+1 || t-origin[g]>=8) {""")])
    return [wide if p==interval.PHASE else p for p in files]


def jars(tmp,a):
    orbit=drift.base.prev.orbit
    jars={}
    for k in "PC":
        path=tmp/k
        path.mkdir()
        generate=eager if k=="P" else lambda folder:interval.generate(folder,False)
        grouped=SimpleNamespace(d=orbit.d,HOOKS=[*orbit.HOOKS,"Work125","View125"],generated=generate)
        with patch.object(drift.base.prev,"orbit",grouped):
            jars[k]=drift.build(path,a,"C")
    return jars


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    drift.collect(parser.parse_args().output,JOBS,plan,sources(),hashes(),jars,annotated)
