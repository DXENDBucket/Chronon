"""Cross the ordinary survival route with the original task, reference and write probes."""
from pathlib import Path
from unittest.mock import patch
import full243_runs as link
import ground277_runs as live
from ground277_runs import lab,base,pointer
from packet268_runs import modified

EXP=lab.ROOT/"experiments/285"
JAVA=EXP/"Lap.java"
JOBS=["0BM","2BM"]
LOG=("life236","lap","ticket")


def sources():
    return live.sources()|link.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                         for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    stage=live.host.instrument(paths,root)
    # Incorporate the original 236/241/243 bytecode probes without the previous movement driver.
    life=link.prev.prev
    with patch.object(life,"instrument",lambda paths,root:[*paths,life.JAVA]):
        joined=link.instrument(stage,root)
    return [*modified(joined,root,{"Visit.java":[
        ("vm.addTransformer(new Vertical());","vm.addTransformer(new Vertical());Lap.setup(vm);"),
        ("tick=i==0?0:i+1;","tick=i==0?0:i+1;Lap.tick(i+1);"),
        ("tick=769+n;","tick=769+n;Lap.tick(tick);")
    ]}),JAVA]


def trial(home,out,j,port,args,detail,flags=()):
    class Observer(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Ddetail285="+str(detail).lower(),*flags)
    with patch.object(base.b,"Server",Observer):
        info=live.trial(home,out,j,port,args)
    for k in LOG if detail else ("lap",):base.record(home,out,j,k)
    return info


def sample(home,out,j,port,args):
    return trial(home,out,j,port,args,True)


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
