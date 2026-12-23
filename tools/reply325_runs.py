"""Pair the actual handler/slot results with the original priority channel on the rebuilt world."""
from pathlib import Path
import sys
from unittest.mock import patch
import lease322_runs as diag
from lease322_runs import lab,base,modified,run,pointer
from dispatch245_runs import JAVA as DISPATCH

EXP=lab.ROOT/"experiments/325"
JOBS=["0BM","1BM"]
TRACE=True
DETAIL=("life236","dispatch","reply325")

def sources():
    return diag.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),EXP/"Move.java",EXP/"Reply.java",EXP/"Plan.md",DISPATCH)}

def instrument(paths,root):
    result=modified(diag.instrument(paths,root),root,{
        "Lap.java":[
            ("        vm.addTransformer(new Lap());","        Move.setup(vm);\n        vm.addTransformer(new Lap());"),
            ("(k.queue instanceof Callbacks?1:0)","(Move.enabled?1:0)")],
        "Callbacks.java":[('return Boolean.getBoolean("array322") ? new Callbacks<>() : original;',
                          'return original;')],
        "Life.java":[("jvm.addTransformer(new Full());",
                      "jvm.addTransformer(new Full());\n        Priority325.setup(jvm);\n        Reply.setup(jvm);")],
        "Dependency.java":[
            ('s==null?-1:s.level());','s==null?-1:s.level());\n        Reply.waiting(t,w,false);'),
            ('if(w!=null && kind==1) w.observed=true;',
             'if(w!=null && kind==1) {w.observed=true;Reply.waiting(t,w,true);}')],
        "Full.java":[("            log(e,0);","            Reply.submitted(e);\n            log(e,0);")]
    })
    channel=root/"Priority325.java"
    channel.write_text(DISPATCH.read_text(encoding="utf8").replace("Dispatch","Priority325"),encoding="utf8",newline="\n")
    return [*result,channel,EXP/"Move.java",EXP/"Reply.java"]

def sample(home,out,j,port,args,trace=True):
    class Trial(base.b.Server):
        def __init__(self,*a):
            super().__init__(*a,"-Dmove325="+str(int(j[0])%2==1).lower(),"-Dwitness322="+str(trace).lower())
    with patch.object(base.b,"Server",Trial),patch.object(diag.prior.prior.prev,"early",lambda _:True):
        info=diag.prior.sample(home,out,j,port,args)
    for k in ("move325",*(DETAIL if trace else ())):base.record(home,out,j,k)
    return info

if __name__=="__main__":run(sys.modules[__name__])
