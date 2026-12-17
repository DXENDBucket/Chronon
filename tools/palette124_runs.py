"""Same actual flush as 123. P and C differ by one ContainerHelper hook."""
import argparse
from pathlib import Path
from unittest.mock import patch

import cuts123_runs as cuts
from cuts123_runs import lab,view,d,era,ref,fast,prior,orbit,plan,validate,check

EXP=lab.ROOT/"experiments/124"
JAVA=[EXP/"Save124.java",EXP/"Palette124.java"]
JOBS=[f"{i}A124{k}" for i,order in enumerate(("CP","PC","CP")) for k in order]
BASE,GEN=cuts.sources,cuts.bench


def sources():
    return BASE() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                     for p in (Path(__file__),*JAVA,cuts.EXP/"runs/manifest.json")}


def bench():
    return ref.replace(GEN(),[("active=true; Trace123.head();",
       "if (step==8) Palette124.audit(world.registryAccess()); active=true; Trace123.head();")])


def build(folder,a,detail):
    hooks=["Save124"] if folder.name=="C" else []
    trace=ref.generated(folder,cuts.JAVA[-1],[
        ("extra_B,sha256","extra_B,hits,miss,sha256"),
        ("a=System.nanoTime();","a=System.nanoTime(); Palette124.active=true;"),
        ("long cost=System.nanoTime()-a;","""int hits=Palette124.hits,miss=Palette124.miss;
        Palette124.reset();
        Palette124.active=false;
        long cost=System.nanoTime()-a;"""),
        ("copy,verify,extra}","copy,verify,extra,hits,miss}")])
    with patch.object(fast.flow,"core",prior.core):
        return view.build(folder,a,bench(),[*d.JAVA[1:],*view.JAVA,*era.JAVA,cuts.JAVA[0],trace,*JAVA],
                          [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105","Cuts123",*hooks])


def run(out,jobs=JOBS):
    with patch.multiple(cuts,build=build,sources=sources,bench=bench):
        cuts.run(out,jobs)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
