"""Trace the actual unload retry branch during a complete 233 ramp plus a separate no-teleport tail."""
from pathlib import Path
from unittest.mock import patch
import pace233_runs as prev
from pace233_runs import base,modified,lab

EXP=lab.ROOT/"experiments/234"
JAVA=EXP/"Retry.java"
JOBS="0HM 0RM 1RM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Retry.premain(jvm);"),
            ("        Probe.end(engine,start,mid,end);","        Retry.after(Loop.index);\n        Probe.end(engine,start,mid,end);")],
        "Loop.java":[("Pace.step(index);","Pace.step(index);\n        Retry.step(index);")]
    }),JAVA]


def sample(home,out,j,port,args):
    class Drain(base.b.Server):
        def wait(self,key,*params,**kwargs):
            answer=super().wait(key,*params,**kwargs)
            if key=="LIVE measured 768":
                super().wait("RETRY measured 768",timeout=20)
                super().wait("RETRY tail 128",timeout=60)
            return answer

    with patch.object(base.b,"Server",Drain):
        info=prev.sample(home,out,j,port,args)
    base.record(home,out,j,"retry234")
    return info


def verify(path,j):
    from retry234_report import one
    one(path,j)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample,verify)
