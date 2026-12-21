"""Recheck the original holder on publication, retaining the #296 protocol and inputs."""
from pathlib import Path
import resume296_runs as prior
from resume296_runs import lab,base,modified,pointer,gate,active,JOBS,sample

EXP=lab.ROOT/"experiments/297"
JAVA=EXP/"Release.java"


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),EXP/"Plan.md",JAVA)}


def instrument(paths,root):
    return [*modified(prior.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Echo());","vm.addTransformer(new Echo());vm.addTransformer(new Release());")],
        "Dispatch.java":[("if(Visit.tick<=0 || clients.isEmpty())return;",
                          "if(Visit.tick<=0 || clients.isEmpty() || Release.defer(phase))return;")]}),JAVA]


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
