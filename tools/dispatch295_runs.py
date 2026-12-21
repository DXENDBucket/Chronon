"""Observe all vanilla dispatch opportunities and client movement in the paid factory."""
from pathlib import Path
from unittest.mock import patch
import revision290_runs as prev
import layer276_runs as layer
from revision290_runs import lab,base,pointer,modified

EXP=lab.ROOT/"experiments/295"
JAVA=EXP/"Dispatch.java"
DOOR=EXP.parent/"281/Door.java"
JOBS=["0BM","1BM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,DOOR,Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    stage=prev.route(paths,root)
    return [*modified([*stage,DOOR],root,{"Visit.java":[
        ("Lap.setup(vm);","Lap.setup(vm);vm.addTransformer(new Door());vm.addTransformer(new Dispatch());")],
        "Door.java":[("Visit.tick<120 || Visit.tick>248","Visit.tick<=0"),
                     ("Visit.tick>=120 && Visit.tick<=248","Visit.tick>0")]}),JAVA]


def capture(home,out,j,port,args,gate,active,flags=()):
    def observe(src,y,enabled):
        assert not enabled
        return layer.edits(src,y,False).replace('Watch.note("chunk",0,x);','')
    params=("-Dcircuit287="+str(gate).lower(),"-Ddispatch295="+str(active).lower(),*flags)
    with patch.object(prev.live,"lean",observe):
        info=prev.capture(home,out,j,port,args,params)
    base.record(home,out,j,"contact")
    return info


def sample(home,out,j,port,args):
    return capture(home,out,j,port,args,prev.old.active(j),False)


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
