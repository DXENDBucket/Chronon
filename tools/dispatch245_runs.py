"""Follow D, the real main executor channel, in each dimension."""
from pathlib import Path
from unittest.mock import patch
import full243_runs as prev
from full243_runs import lab,modified,base

EXP=lab.ROOT/"experiments/245"
JAVA=EXP/"Dispatch.java"
JOBS="0RM 0HM 1RM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Life.java":[("jvm.addTransformer(new Full());","jvm.addTransformer(new Full());\n        Dispatch.setup(jvm);")],
        "Retry.java":[("if(tail<384)", "if(tail<768)"),("RETRY tail 384","RETRY tail 768")]
    }),JAVA]


def sample(home,out,j,port,args):
    class Extended(base.b.Server):
        def wait(self,key,*params,**kwargs):
            if key=="RETRY tail 384":
                key="RETRY tail 768"
                kwargs["timeout"]=120
            return super().wait(key,*params,**kwargs)
    with patch.object(base.b,"Server",Extended):
        info=prev.prev.sample(home,out,j,port,args)
    base.record(home,out,j,"dispatch")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
