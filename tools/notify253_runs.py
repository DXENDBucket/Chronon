"""Rotate unmodified, release at real sorter return and timer-only control without per-task probes."""
from pathlib import Path
from unittest.mock import patch
import quiet247_runs as prev
from quiet247_runs import base,lab,people
from wake252_runs import wake,JAVA

EXP=lab.ROOT/"experiments/253"
# Both active arms use the #247 naming scheme. Replicas 3/4/5 suppress countdown.
JOBS="0BRM 0ARM 3ARM 1ARM 4ARM 1BRM 5ARM 2BRM 2ARM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,Path(__file__).with_name("wake252_runs.py"),EXP/"Plan.md",Path(__file__))}


def guarded(paths,root):
    return prev.modified(wake(paths,root),root,{"Handoff.java":[
        ("MARGIN=2_000_000","MARGIN=30_000_000"),
        ("if(ns>=extra-start){disable();return;}",
         'if(ns>=extra-start){System.err.println("LATE ns="+ns+" budget="+(extra-start));disable();return;}'),
        ("if(loop!=null){disable();return;}",
         'if(loop!=null){System.err.println("NESTED loop");disable();return;}'),
        ("if(outer){disable();return;}",
         'if(outer){System.err.println("NESTED poll");disable();return;}'),
        ("if(wanted!=null){disable();return;}",
         'if(wanted!=null){System.err.println("NESTED feedback");disable();return;}')
    ]})


def instrument(paths,root):
    return guarded(prev.instrument(paths,root),root)


def sample(home,out,j,port,args):
    value=str(int(j[0])>=3).lower()
    class Switch(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dclock252="+value)
    with patch.object(base.b,"Server",Switch):
        info=prev.sample(home,out,j,port,args)
    marker="CLOCK "+value
    raw=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    base.check(marker in raw and ("CLOCK "+str(value=="false").lower()) not in raw,"unexpected mode")
    (out/(j+"-clock.txt")).write_text(marker+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
