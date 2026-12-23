"""Trace the bound main queues and compare the host handle with a direct completion."""
from pathlib import Path
import sys
from unittest.mock import patch
import lease322_runs as diag
from lease322_runs import lab,base,modified,run,pointer

EXP=lab.ROOT/"experiments/328"
JOBS=["0BM","1BM"]
TRACE=True
DETAIL=("watch328",)

def sources():
    return diag.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),EXP/"Bridge.java",EXP/"Watch.java",EXP/"Plan.md")}

def instrument(paths,root):
    result=modified(diag.instrument(paths,root),root,{
        "Lap.java":[
            ("        vm.addTransformer(new Lap());","        Bridge.setup(vm);\n        vm.addTransformer(new Lap());"),
            ("(k.queue instanceof Callbacks?1:0)+(witness?2:0)","(Bridge.enabled?1:0)+(Bridge.trace?2:0)")],
        "Callbacks.java":[('return Boolean.getBoolean("array322") ? new Callbacks<>() : original;',
                          'return original;')]
    })
    return [*result,EXP/"Bridge.java",EXP/"Watch.java"]

def sample(home,out,j,port,args,trace=True):
    class Trial(base.b.Server):
        def __init__(self,*a):
            super().__init__(*a,"-Ddirect328="+str(int(j[0])%2==1).lower(),
                             "-Dinspect328="+str(trace).lower(),"-Dwitness322=false")
    with patch.object(base.b,"Server",Trial),patch.object(diag.prior.prior.prev,"early",lambda _:True):
        info=diag.prior.sample(home,out,j,port,args)
    for k in ("bridge328",*(DETAIL if trace else ())):base.record(home,out,j,k)
    return info

if __name__=="__main__":run(sys.modules[__name__])
