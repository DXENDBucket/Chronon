"""Counterfactual timed await with or without publication-dependent release."""
from pathlib import Path
from unittest.mock import patch
import budget249_runs as prev
from budget249_runs import base,lab,modified

EXP=lab.ROOT/"experiments/252"
JAVA=EXP/"Wake.java"
# Both runs install the active #246 hooks. 1 suppresses countdown only.
JOBS=["0ARM","1ARM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def wake(paths,root,audit=False):
    gate=next(p.read_text(encoding="utf8") for p in paths if p.name=="Handoff.java")
    changes={"Handoff.java":[
        ("class Request {","class Request extends Wake {"),
        ("        volatile boolean done;\n",""),
        ("r.done=true;","r.signal();"),
        (gate[gate.index("    static long spin("):gate.index("    public static void before")],""),
        ("spin(r,start)","r.pause(start)"),
        ("arm=0;", "arm=0;Wake.result=0;Wake.elapsed=0;"),
        ('System.out.println("HANDOFF ', 'System.out.println("CLOCK "+Wake.clock);\n            System.out.println("HANDOFF ')
    ]}
    if audit:
        changes["Budget.java"]=[
            ("static long start,left;","static long start,left,entry,elapsed;\n    static int outcome;"),
            ("start=stamp;", """start=stamp;
        entry=stamp-Life.zero;
        outcome=Wake.result;
        elapsed=Wake.elapsed;"""),
            ('extra,left,exit");','extra,left,exit,outcome,elapsed,entry");'),
            ('0,0,0,0,0,0,0,0,0,0");','0,0,0,0,0,0,0,0,0,0,0,0,0");'),
            ('+left+","+end);','+left+","+end+","+outcome+","+elapsed+","+entry);')]
    return [*modified(paths,root,changes),JAVA]


def instrument(paths,root):
    return wake(prev.instrument(paths,root),root,True)


def sample(home,out,j,port,args):
    value=str(j[0]=="1").lower()
    class Switch(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dclock252="+value)
    with patch.object(base.b,"Server",Switch):
        info=prev.sample(home,out,j,port,args)
    marker="CLOCK "+value
    base.check(marker in (home/"trial.log").read_text(encoding="utf8",errors="replace"),"wrong latch mode")
    (out/(j+"-clock.txt")).write_text(marker+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
