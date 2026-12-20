"""Trace original generation task waits only during the fixed first circuit."""
from pathlib import Path
import scout256_runs as prev
from scout256_runs import lab,base,modified,sample

EXP=lab.ROOT/"experiments/258"
JAVA=EXP/"Barrier.java"
JOBS=["0BM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Scout());",
                       "vm.addTransformer(new Scout());vm.addTransformer(new Barrier());")]
    }),JAVA]


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
