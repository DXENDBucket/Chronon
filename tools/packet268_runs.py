"""Track actual serverbound use on the same input as #266."""
from pathlib import Path
import place266_runs as prev
from place266_runs import lab,modified,base,sample,JOBS

EXP=lab.ROOT/"experiments/268"
JAVA=EXP/"Packet.java"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md",JAVA)}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Use());","vm.addTransformer(new Use());vm.addTransformer(new Packet());")
    ]}),JAVA]


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
