"""Trace the real budget gate separately from the clean ordered-iteration A/B."""
from pathlib import Path
import cover219_runs as base
from cover219_runs import lab,modified,check

EXP=lab.ROOT/"experiments/220"
SCAN=EXP/"Scan220.java"
MODES={"R":"trace","V":"verify","A":"array","B":"off"}
# Same 214 stock. R/V are diagnostic. U means 214 clocks only, no inner probes.
JOBS="0RE 0RN 0VT 0BU 0AU 1AU 1BU 2BU 2AU".split()


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (SCAN,Path(__file__))}


def instrument(paths,root):
    return [*modified(base.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Scan220.premain(jvm);")],
        "Loop.java":[("Cover.step(index);","Cover.step(index);\n        Scan220.step(index);")]}),SCAN]


def sample(home,out,j,port,args):
    mode=MODES[j[1]]
    info=base.sample(home,out,j,port,args,extra=("-Dscan220="+mode,))
    lines=[s.split("SCAN220 ")[-1] for s in (home/"trial.log").read_text(encoding="utf8",errors="replace")
           .splitlines() if "SCAN220 " in s]
    if mode in ("trace","verify"):
        base.record(home,out,j,"scan220")
    (out/(j+"-scan.txt")).write_text("".join(s+"\n" for s in lines),encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
