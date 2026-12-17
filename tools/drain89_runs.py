"""Measure the guarded nonempty source branch on fully supplied production lines."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import renew87_runs as prev
import stages88_runs as trial
from renew87_runs import d,lab,s,ref,h,check,f,plan,witness,SIZES,FAST,flow,costs

EXP=lab.ROOT/"experiments/89"
JOBS=[f"{i}A89{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
STATIC=True


def sources():
    return prev.sources() | trial.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                       for p in (Path(__file__),trial.EXP/"runs/pull88.csv",trial.EXP/"runs/ref88.csv")}


def bench(arm):
    code=d.bench("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Flow83.reset();","Flow83.reset(); Extract88.hits=0;"),
        ("pipe,raw\\n","pipe,raw,via\\n"),
        ("Flow83.pushed,Flow83.pulled}","Flow83.pushed,Flow83.pulled,Extract88.hits}") ])


def hashes():
    return prev.hashes() | trial.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def tuned(folder,a,source,pull,static):
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(source,encoding="utf8",newline="\n")
    if pull:
        core=trial.core(folder,"pull88")
    else:
        fast=folder/"Fast65.java"
        fast.write_text(FAST.generated()["Fast65.java"],encoding="utf8",newline="\n")
        core=[fast]+[p for p in FAST.CORE if p not in flow.e.CORE]+flow.core(folder,True)
    hooks=FAST.MIXINS.copy()
    if static:
        core.append(prev.g.HOOK)
        hooks.append("Success86")
    return ref.jar(folder,a,[path,h.host.JAVA[1],s.PRESSURE,*core],hooks)


def build(tmp,a,arm):
    if arm=="P":
        return prev.build(tmp,a,"C" if STATIC else "P")
    return tuned(tmp/"extract",a,bench(arm),True,STATIC)


def annotated(rows,job):
    for r in prev.annotated(rows,job[:-1]+("C" if STATIC else "P")):
        k=r["step"]
        if job[-1]=="C":
            check(r["via"]==r["size"]*int(k%8==0 and k<184),"nonempty pulls")
        else:
            check("via" not in r,"unexpected specialization")
        yield r


def bind():
    return patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                          build=build,sources=sources,hashes=hashes,costs=costs)


def run(out):
    import stages88_report as v
    v.verify(d.pressure(trial.EXP/"runs/pull88.csv"),"pull88",d.pressure(trial.EXP/"runs/ref88.csv"))
    with bind():
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
