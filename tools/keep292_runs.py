"""Keep detached post-write NBT copies in the closed fixture; compare ordinary storage first."""
import csv
from pathlib import Path
import shutil
import revision290_runs as prev
from revision290_runs import lab,base,pointer,modified
import retain291_runs as worker

EXP=lab.ROOT/"experiments/292"
JOBS="8BM 0BM 1BM 3BM 2BM 4BM 5BM 7BM 6BM".split()


def sources():
    return prev.sources()|worker.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                            for p in (Path(__file__),EXP/"Plan.md")}


def mode(j):return "shadow" if j=="8BM" else "live" if int(j[0])%2 else "off"


def gate(j):return j not in ("6BM","7BM")


def instrument(paths,root):
    return [*modified(prev.route(paths,root),root,{"Visit.java":[
        ("Lap.setup(vm);","Lap.setup(vm);Retain.setup(vm);"),
        ("Lap.tick(i+1);","Lap.tick(i+1);Retain.tick=tick;"),
        ("Lap.tick(tick);","Lap.tick(tick);Retain.tick=tick;")]}),worker.JAVA]


def receipt(path,j):
    with (path/f"{j}-retain.csv").open(encoding="ascii") as stream:
        data=list(csv.DictReader(stream))
    base.check(data and len(data)%14==0 and all(v["hooks"]=="3" and v["mode"]==mode(j)
        and v["closed"]=="1" and v["held"]==v["mismatch"]==v["late"]=="0" and
        int(v["peak"])<=int(v["limit"])==2097152 for v in data),"storage contract")
    if mode(j)=="shadow":base.check(sum(int(v["hits"]) for v in data)>0,"untested shadow")
    return data


def sample(home,out,j,port,args):
    if mode(j)=="live":receipt(out,"8BM")
    info=prev.capture(home,out,j,port,args,("-Dcircuit287="+str(gate(j)).lower(),"-Dretain291="+mode(j)))
    shutil.copyfile(home/"retain.csv",out/f"{j}-retain.csv")
    receipt(out,j)
    if j[0] in "67":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
