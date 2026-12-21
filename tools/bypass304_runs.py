"""Retain vanilla player updates, dispatch, time gate and writes. Toggle only the 303 reader."""
from pathlib import Path
import shutil
from unittest.mock import patch
import release297_runs as prior
import cell303_runs as cells
from release297_runs import lab,base,pointer,modified

EXP=lab.ROOT/"experiments/304"
JOBS="6BM 0BM 1BM 3BM 2BM 4BM 5BM 8BM 9BM".split()


def sources():
    return prior.sources()|cells.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                          for p in (Path(__file__),EXP/"Plan.md")}


def mode(j):return "S" if j=="6BM" else "E" if int(j[0])%2 else "B"


def gate(j):return False


def instrument(paths,root):
    return [*modified(prior.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Release());",
         'vm.addTransformer(new Release());Holes.install(vm,System.getProperty("holes304","B"),new File("holes.csv"));')
    ]}),cells.build(root)]


def sample(home,out,j,port,args):
    capture=prior.prior.old.capture
    def observe(*a):
        return capture(*a,("-Dholes304="+mode(j),))
    with patch.object(prior.prior,"gate",gate),patch.object(prior.prior,"active",gate),patch.object(
            prior.prior.old,"capture",observe):
        info=prior.sample(home,out,j,port,args)
    if j in ("8BM","9BM"):
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    base.record(home,out,j,"holes")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
