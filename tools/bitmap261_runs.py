"""Observe the old-terrain bitmap producers and consumers under real first visits."""
from pathlib import Path
import barrier258_runs as prev
from barrier258_runs import lab,base,modified,JOBS

EXP=lab.ROOT/"experiments/261"
JAVA=EXP/"Scans.java"
LOG=("regions","calls","joins","slots")


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Barrier());","vm.addTransformer(new Barrier());Scans.premain(vm);")],
        "Barrier.java":[("if(kind==3 && future!=null)","Scans.task(task.id,kind);\n            if(kind==3 && future!=null)")]
    }),JAVA]


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    for key in LOG:base.record(home,out,j,key)
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
