"""Keep selection and reply order under audit, vary only waiting at the same server poll."""
from pathlib import Path
from unittest.mock import patch
import dispatch245_runs as prev
from dispatch245_runs import base,modified,lab

EXP=lab.ROOT/"experiments/246"
JAVA=EXP/"Handoff.java"
JOBS="0ARM 0BRM 1BRM 1ARM 2ARM 2BRM 0BHM 0AHM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Life.java":[("Dispatch.setup(jvm);","Dispatch.setup(jvm);\n        Handoff.setup(jvm);"),
                     ("step=index+1;","Handoff.boundary(index);\n        step=index+1;")]
    }),JAVA]


def sample(home,out,j,port,args):
    original=base.b.Server
    class Switch(original):
        def __init__(self,*params):
            super().__init__(*params,"-Dprobe246=true","-Dhandoff246="+str(j[1]=="A").lower())
    key=j[0]+j[2:]
    with patch.object(base.b,"Server",Switch):
        info=prev.sample(home,out,key,port,args)
    for f in list(out.glob(key+"*")):
        dest=f.with_name(j+f.name[len(key):])
        base.check(not dest.exists(),"existing results")
        f.rename(dest)
    base.record(home,out,j,"handoff")
    marker="HANDOFF "+str(j[1]=="A").lower()+" true 8 3"
    base.check(marker in (home/"trial.log").read_text(encoding="utf8",errors="replace"),"wrong mode")
    (out/(j+"-mode.txt")).write_text(marker+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
