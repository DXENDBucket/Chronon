"""Observe queue publication, head tests, removal and execution without making an extra request."""
from pathlib import Path
import rush316_runs as prior
from rush316_runs import lab,base,modified,pointer

EXP=lab.ROOT/"experiments/318"
JAVA=EXP/"Admission.java"
JOBS=["1BM"]

def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (JAVA,Path(__file__),EXP/"Plan.md")}

def instrument(paths,root):
    return [*modified(prior.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Arrival());","vm.addTransformer(new Arrival());vm.addTransformer(new Admission());")],
        "Loop.java":[("private static volatile Object server;","static volatile Object server;"),
                     ("Long at=submitted.remove(item);","Admission.run(item);Long at=submitted.remove(item);")],
        "Pace.java":[('Visit.event("order",','Admission.mark("qOrder",x>>4,0);Visit.event("order",')],
        "Lap.java":[("k.initial=k.open;","Admission.mark(\"qOpen\",k.world,k.open);k.initial=k.open;"),
                    ("here=stack.poll();",'Admission.mark("qClose",k.world,k.polls);here=stack.poll();')]
    }),JAVA]

def sample(home,out,j,port,args):
    return prior.sample(home,out,j,port,args)

if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
