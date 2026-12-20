"""Repeat #268 unchanged, including its ordinary packet timing and player actions."""
from pathlib import Path
import shutil
import packet268_runs as prev
from packet268_runs import lab,base,instrument

EXP=lab.ROOT/"experiments/270"
JOBS="0BM 0EM 1EM 1BM 2BM 2EM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md")}


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    if j[0]=="0":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
