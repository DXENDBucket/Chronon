"""Test an alternative time-gate contract on the closed #285 fixture only."""
from pathlib import Path
import shutil
from unittest.mock import patch
import lap285_runs as survey
from lap285_runs import lab,live,base,pointer,modified

EXP=lab.ROOT/"experiments/287"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 7BM 6BM 8BM 9BM".split()


def sources():
    return survey.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (EXP/"Plan.md",Path(__file__))}


def detail(j):return j[0] in "89"


def layer(j):return j[0] in "67"


def active(j):return bool(int(j[0])%2)


def instrument(paths,root):
    return modified(survey.instrument(paths,root),root,{"Lap.java":[
        ("static final boolean detail=", 'static final boolean closeCircuit=Boolean.getBoolean("circuit287");\n    static final boolean detail='),
        ("return allow; // survey only",'''if(closeCircuit && time>1) {
            // No mutation of N, q, holder references or Futures. Exit only the poll loop.
            k.won=1;
            return false;
        }
        return allow;''')]})


def sample(home,out,j,port,args):
    lean=live.lean
    with patch.object(live,"lean",lambda src,y,_:lean(src,y,layer(j))):
        info=survey.trial(home,out,j,port,args,detail(j),("-Dcircuit287="+str(active(j)).lower(),))
    if layer(j):
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
