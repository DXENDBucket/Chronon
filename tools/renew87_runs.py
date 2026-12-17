"""Measure the effect of skipping one more static hopper notification."""
import argparse
from pathlib import Path
from unittest.mock import patch

import chain84_runs as d
import gather86_runs as g
from chain84_runs import lab,s,ref,h,check,f,plan,witness,SIZES,FAST,flow,costs

EXP=lab.ROOT/"experiments/87"
JOBS=[f"{i}A87{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
TICKS=193


def hashes():
    baseline=d.hashes()
    return baseline | {"P":baseline["C"],"behavior":g.hashes()["probe"]}


def sources():
    return d.sources() | g.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                       for p in (Path(__file__),g.EXP/"runs/fast86.csv")}


def build(tmp,a,arm):
    folder=tmp/("supply"+arm)
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(d.bench("C"),encoding="utf8",newline="\n")
    fast=folder/"Fast65.java"
    fast.write_text(FAST.generated()["Fast65.java"],encoding="utf8",newline="\n")
    core=[p for p in FAST.CORE if p not in flow.e.CORE]+flow.core(folder,True)
    hooks=FAST.MIXINS.copy()
    if arm=="C":
        core.append(g.HOOK)
        hooks.append("Success86")
    return ref.jar(folder,a,[path,fast,h.host.JAVA[1],s.PRESSURE,*core],hooks)


def annotated(rows,job):
    if job[-1]=="P":
        yield from d.annotated(rows,job[:-1]+"C")
        return
    check(job[-1]=="C","arm")
    check(len(rows)==len(SIZES)*TICKS,"row count")
    baseline=[]
    for i,r in enumerate(rows):
        idx,k=divmod(i,TICKS)
        check("pipe" in r and "raw" in r,f"transit counters at {k}")
        extra=SIZES[idx] if k<=184 and k%8==0 else 0
        baseline.append(dict(r,pipe=r["pipe"]-extra))
    # The baseline check enforces the exact pipe delta and leaves raw unchanged.
    for r,original in zip(d.annotated(baseline,job[:-1]+"C"),rows,strict=True):
        yield dict(r,pipe=original["pipe"],raw=original["raw"])


def bind():
    return patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                          build=build,sources=sources,hashes=hashes,costs=costs)


def run(out):
    import gather86_report as late
    late.verify(d.pressure(g.EXP/"runs/fast86.csv"),"fast86")
    import flow83_report as verify
    verify.verify(d.pressure(d.TRACE),"flow83",d.pressure(flow.EXP/"runs/observe83.csv"))
    with bind():
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
