"""Increase the rate of actual teleport commands without increasing the tick rate."""
from pathlib import Path
import uniform231_runs as prev
from uniform231_runs import base,modified,lab

EXP=lab.ROOT/"experiments/233"
JAVA=EXP/"Pace.java"
JOBS="0HM 0CM 0RM 1HM".split()
ISLANDS={"C":1,"H":2,"R":8}


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("        long mid=System.nanoTime();",
             "        Pace.move(server,Loop.index);\n        long mid=System.nanoTime();")],
        "Loop.java":[("    private static int top,index;","    static int top,index;"),
                     ("Uniform.step(index);","Pace.step(index);")]
    }),JAVA]


def sample(home,out,j,port,args):
    info=base.sample(home,out,j,port,args,extra=("-Dislands233="+str(ISLANDS[j[1]]),))
    base.record(home,out,j,"pace233")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
