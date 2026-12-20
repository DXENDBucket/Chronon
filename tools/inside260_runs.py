"""Resolve slow synchronous segments of existing centre tasks by sampling their actual threads."""
from pathlib import Path
import barrier258_runs as prev
from barrier258_runs import lab,base,modified,sample,JOBS

EXP=lab.ROOT/"experiments/260"
JAVA=EXP/"Inside.java"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("if(i==1)event","if(i==96)Inside.start();\n        if(i==1)event")],
        "Barrier.java":[("if(kind==3 && future!=null)","Inside.track(x,task.id,target,kind);\n            if(kind==3 && future!=null)")]
    }),JAVA]


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
