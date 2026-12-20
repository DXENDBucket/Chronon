"""Follow unload requests past reactivation and track actual generation leases."""
from pathlib import Path
from unittest.mock import patch
import retry234_runs as prev
from retry234_runs import base,modified,lab

EXP=lab.ROOT/"experiments/236"
JAVA=EXP/"Life.java"
JOBS="0RM 0HM 1RM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("Retry.premain(jvm);","Retry.premain(jvm);\n        Life.premain(jvm);")],
        "Retry.java":[("if(tail<128)", "if(tail<384)"),("RETRY tail 128","RETRY tail 384"),
                      ("if(pending==null) { first++;","if(pending==null) { Life.arm(holder,f); first++;"),
                      ("holders[slot]=holder;","Life.fail(holder,ref); holders[slot]=holder;"),
                      ("for(int i=0;i<size;i++) holders[used[i]]=null;",
                       """for(int i=0;i<size;i++) {
            Life.total(holders[used[i]],repeats[used[i]]);
            holders[used[i]]=null;
        }
        Life.next(index);""")]
    }),JAVA]


def sample(home,out,j,port,args):
    class Drain(base.b.Server):
        def wait(self,key,*params,**kwargs):
            answer=super().wait(key,*params,**kwargs)
            if key=="LIVE measured 768":
                super().wait("RETRY measured 768",timeout=20)
                super().wait("RETRY tail 384",timeout=80)
            return answer

    with patch.object(base.b,"Server",Drain):
        info=prev.prev.sample(home,out,j,port,args)
    for name in ("retry234","life236"):
        base.record(home,out,j,name)
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
