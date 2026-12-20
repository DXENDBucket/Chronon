"""Inspect actual synchronous waits under ServerPlayer.tick, with stationary and sprint controls."""
from pathlib import Path
from unittest.mock import patch
import pace233_runs as prev
from pace233_runs import base,lab,modified

EXP=lab.ROOT/"experiments/242"
JAVA=EXP/"PlayerWait.java"
JOBS="0RM 0HM 0HE 0RE 0S 0B 0N 0E 0M 0O".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        PlayerWait.premain(jvm);")],
        "Loop.java":[("Pace.step(index);","Pace.step(index);\n        PlayerWait.step(index);"),
                     ("if(stack[top]!=id)", "if(id==4) PlayerWait.park(ns);\n        if(stack[top]!=id)")],
        "Pace.java":[("if(index<128", "if(islands==0 || index<128"),
                     ("if(i!=768)", "if(islands==0 || i!=768)")]
    }),JAVA]


def sample(home,out,j,port,args):
    runtime=base.online.client.runtime
    def bounded(*params):
        cmd,info=runtime(*params)
        base.check(cmd.count("-Xmx2G")==1,"client VM")
        return cmd.replace("-Xmx2G","-Xmx2G -Dsun.net.client.defaultReadTimeout=8000 "
                           "-Dsun.net.client.defaultConnectTimeout=8000"),info

    old=base.attach
    def attach(stack,s,args,arm,a):
        return old(stack,s,args,arm,"M" if len(j)==3 else a)

    with patch.object(base,"attach",attach),patch.object(base.online.client,"runtime",bounded):
        info=base.sample(home,out,j,port,args,extra=("-Dislands233="+str(prev.ISLANDS[j[1]] if len(j)==3 else 0),))
    for name in ["player242","stacks242"]+(["pace233"] if len(j)==3 else []):
        base.record(home,out,j,name)
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
