"""Extend the #261 diagnostics with the original world-generation queue and replies."""
from pathlib import Path
import bitmap261_runs as prev
from bitmap261_runs import lab,base,modified

EXP=lab.ROOT/"experiments/269"
JAVA=EXP/"Lane.java"
JOBS=["0BM","1BM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md",JAVA)}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("Scans.premain(vm);","Scans.premain(vm);Lane.setup(vm);")],
        "Scans.java":[("tick=Visit.tick,worker,task","tick=Visit.tick,turn=Lane.turn(),worker,task"),
                      ('r,old,begin,end,thread"','r,old,begin,end,thread,turn"'),
                      ('+q.end+","+q.thread);','+q.end+","+q.thread+","+q.turn);')]
    }),JAVA]


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    base.record(home,out,j,"lane")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
