"""Collect the original worldgen, storage and send gates on the paired survival fixture."""
from pathlib import Path
from unittest.mock import patch
import ground277_runs as live
import lane269_runs as lane
import scout256_runs as scout
from ground277_runs import lab,base,pointer

EXP=lab.ROOT/"experiments/281"
JAVA=EXP/"Door.java"
JOBS=["0BM","2BM"]
LOG=[*lane.prev.LOG,"lane"]


def sources():
    return live.sources()|lane.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                        for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def instrument(paths,root):
    stage=live.host.instrument(paths,root)
    # The 277 host already includes the common 256 base. Append just the 258/261/269 pass.
    with patch.object(scout,"instrument",lambda paths,root:paths):
        paths=lane.instrument(stage,root)
    return [*lane.modified(paths,root,{"Visit.java":[("Lane.setup(vm);",
            "Lane.setup(vm);vm.addTransformer(new Door());")]}),JAVA]


def sample(home,out,j,port,args):
    info=live.trial(home,out,j,port,args)
    for key in LOG:base.record(home,out,j,key)
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
