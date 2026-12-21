"""Hold continuation eligibility fixed, switch only the original batch-end flush argument."""
from pathlib import Path
from unittest.mock import patch
import host311
import progress310_slow
import progress310_runs as prev
from progress310_runs import lab,base,gate,modified,pointer

EXP=lab.ROOT/"experiments/314"
JAVA=EXP/"BatchFlush.java"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 7BM 6BM 8BM 9BM".split()


def sources():
    return prev.sources()|progress310_slow.extra()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (JAVA,Path(host311.__file__),Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Arrival());","vm.addTransformer(new Arrival());vm.addTransformer(new BatchFlush());")]}),JAVA]


def detailed(j):return j[0] not in "67"
def slow(j):return j[0] in "89"
def early(j):return int(j[0])%2==1


def sample(home,out,j,port,args):
    old=prev.prior.prior.old
    capture=old.capture
    def options(h,o,key,p,a,g,active,flags):
        base.check(j==key and not g and flags==("-Dholes304=B",),"route")
        return capture(h,o,key,p,a,False,True,(*flags,"-Dearly314="+str(early(j)).lower(),
                                               "-Dtrace314="+str(detailed(j)).lower()))
    with patch.object(old,"capture",options),patch.object(prev,"client",progress310_slow.client),patch.object(
            prev,"detailed",detailed),patch.object(prev,"slow",slow),host311.observe(base,home):
        info=prev.sample(home,out,j,port,args)
    base.record(home,out,j,"machine")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
