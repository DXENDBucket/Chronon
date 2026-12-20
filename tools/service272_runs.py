"""Remove per-message tracing, retaining the two users, use gates and submitter accounting."""
from pathlib import Path
import inline271_runs as prev
from inline271_runs import base,lab,modified

EXP=lab.ROOT/"experiments/272"
JOBS="0EM 1EM 3EM 2EM 4EM 5EM 6BM 7BM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md",EXP/"Vertical.java")}


def instrument(paths,root):
    return [*modified(prev.build(paths,root,False),root,{"Visit.java":[
        ("Inline.setup(vm);","Inline.setup(vm);vm.addTransformer(new Vertical());")]}),EXP/"Vertical.java"]


def sample(home,out,j,port,args):
    return prev.sample(home,out,j,port,args,detailed=False)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
