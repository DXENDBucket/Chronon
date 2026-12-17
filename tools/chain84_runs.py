"""Do verified transit marks lower the cost of synchronously moving items?"""
import argparse
import hashlib
import re
from pathlib import Path
from unittest.mock import patch

import flow83_runs as flow
import supply82_runs as a
from supply82_runs import lab,s,ref,h,check,f,plan,witness,SIZES
from scale59_report import pressure

EXP=lab.ROOT/"experiments/84"
JOBS=[f"{i}A84{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
TRACE=flow.EXP/"runs/flow83.csv"
FAST=f.d


def sources():
    return a.sources() | flow.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                       for p in (Path(__file__),TRACE)}


def bench(arm):
    code=a.bench("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("long approval=System.nanoTime()-stamp;",'''check(Flow83.approve(level,pos,live),"unsupported flow");
        long approval=System.nanoTime()-stamp;'''),
        ("Fast65.skips=0;","Fast65.skips=0;\n        Flow83.reset();"),
        ("empty,store\\n","empty,store,pipe,raw\\n"),
        ("Fast65.skips,Epoch67.store}","Fast65.skips,Epoch67.store,Flow83.pushed,Flow83.pulled}") ])


def hashes():
    code={k:bench(k) for k in "PC"}
    code.update(epoch=flow.generated(),fast=FAST.generated()["Fast65.java"])
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in code.items()}


def build(tmp,a,arm):
    folder=tmp/("supply"+arm)
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(bench(arm),encoding="utf8",newline="\n")
    fast=folder/"Fast65.java"
    fast.write_text(FAST.generated()["Fast65.java"],encoding="utf8",newline="\n")
    core=FAST.CORE
    if arm=="C":
        core=[p for p in core if p not in flow.e.CORE]+flow.core(folder,True)
    return ref.jar(folder,a,[path,fast,h.host.JAVA[1],s.PRESSURE,*core],FAST.MIXINS)


def annotated(rows,job):
    source=pressure(TRACE)
    for r in a.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            k=r["step"]
            event=0 if k==0 else 8 if k%8==0 and k<184 else 24 if k==184 else 32
            for key in ("pipe","raw"):
                check(r[key]==r["size"]*source[event][key],f"{key} count at {k}")
        else:
            check("pipe" not in r,"control")
        yield r


def costs(job):
    log=(lab.WORK/f"guard49-{job}.log").read_text(encoding="utf8",errors="replace")
    raw=re.findall(r"^(CERT60|RELEASE60) (\d+) (\d+)\s*$",log,re.M)
    check([(k,int(n)) for k,n,v in raw]==[(k,n) for n in f.SIZES for k in ("CERT60","RELEASE60")],"certificates")
    return [[k,int(n),int(v)] for k,n,v in raw]


def bind():
    return patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,build=build,sources=sources,hashes=hashes,costs=costs)


def run(out):
    import flow83_report as verify
    verify.verify(pressure(TRACE),"flow83",pressure(flow.EXP/"runs/observe83.csv"))
    with bind():
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
