"""Test lazy membership with the original live future reads, shuffle and callbacks."""
from pathlib import Path
import cover219_runs as base
from cover219_runs import lab,modified

EXP=lab.ROOT/"experiments/223"
PATCH=EXP/"Subset223.java"
MODES={"R":"trace","V":"verify","A":"array","B":"off"}
JOBS="0RN 0VN 0VT 0AU 0BU 1BU 1AU 2AU 2BU".split()


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (PATCH,Path(__file__))}


def instrument(paths,root):
    return [*modified(base.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Subset223.premain(jvm);")],
        "Loop.java":[("Cover.step(index);","Cover.step(index);\n        Subset223.step(index);")]}),PATCH]


def sample(home,out,j,port,args):
    mode=MODES[j[1]]
    info=base.sample(home,out,j,port,args,extra=("-Dsubset223="+mode,))
    lines=[s.split("SUBSET223 ")[-1] for s in (home/"trial.log").read_text(encoding="utf8",errors="replace")
           .splitlines() if "SUBSET223 " in s]
    if mode in ("trace","verify"):
        base.record(home,out,j,"subset223")
    (out/(j+"-subset.txt")).write_text("".join(s+"\n" for s in lines),encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
