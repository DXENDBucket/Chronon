"""Instrument the FULL producer behind the selected wait of #241."""
from pathlib import Path
import layer241_runs as prev
from layer241_runs import base,lab,modified

EXP=lab.ROOT/"experiments/243"
JAVA=EXP/"Full.java"
JOBS=["0RM","1RM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Life.java":[
        ("jvm.addTransformer(new Life());","jvm.addTransformer(new Life());\n        jvm.addTransformer(new Full());"),
        ("        Dependency.boundary();","        Full.tick();\n        Dependency.boundary();")
    ]}),JAVA]


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,prev.sample)
