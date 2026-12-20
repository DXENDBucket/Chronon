"""Vary in-flight IOWorker requests. Every position still goes through Minecraft's mailbox."""
from pathlib import Path
import csv
import shutil
from unittest.mock import patch
import ground277_runs as live
from ground277_runs import base,lab,check,pointer
from window282_report import JAVA
from packet268_runs import modified

EXP=lab.ROOT/"experiments/283"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 7BM 6BM 8EM 9EM".split()
REMOTE={(x,z) for x in range(1,8) for z in (-1,0)}


def layer(j):
    return int(j[0])<6 or j=="9EM"


def depth(j):
    return 0 if j[1]=="E" else 32 if int(j[0])%2 else 1


def sources():
    return live.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(live.host.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Vertical());",'''vm.addTransformer(new Vertical());
        if(mode.equals("B"))Window.setup(vm,Integer.getInteger("flight283"));''')]}),JAVA]


def validate(rows,j):
    positions={(v["rx"],v["rz"]) for v in rows}
    check(len(positions)==len(rows) and REMOTE<=positions,"region coverage")
    for v in rows:
        remote=(v["rx"],v["rz"]) in REMOTE
        check(v["width"]==v["peak"]==(depth(j) if remote else 1) and
              v["done"]==v["issued"]==1024 and v["failed"]==v["bits"]==0 and
              v["elapsed"]>0 and (not remote or v["before"]==v["after"]==0),"storage boundary "+str(v))


def sample(home,out,j,port,args):
    for x,z in REMOTE:
        check(not (home/f"world/region/r.{x}.{z}.mca").exists(),"fresh region")
    class Trial(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dflight283="+str(depth(j)))
    original=live.lean
    with patch.object(base.b,"Server",Trial),patch.object(live,"lean",lambda src,y,_:original(src,y,layer(j))):
        info=live.trial(home,out,j,port,args)
    if j in ("6BM","7BM"):
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    if depth(j):
        with (home/"window.csv").open(encoding="ascii") as f:
            validate([{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)],j)
        base.record(home,out,j,"window")
    else:check(not (home/"window.csv").exists(),"unexpected second transformer")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
