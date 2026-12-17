"""Original production jar, fresh unhooked reference versus an all-on closed-layout probe."""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile

import power68_runs as d
import notify60_runs as n
from power68_runs import check,base,s,ref,lab,h

EXP=lab.ROOT/"experiments/69"
SIZES=(55296,61440,64512)
JOBS=[f"{i}A69{arm}" for i,pair in enumerate(n.ORDER) for arm in pair]


def plan(job):
    return [(f"n{n}",n,64,184) for n in SIZES]


def sources():
    return d.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(arm):
    code=ref.replace(n.bench(arm),[("N=61440","N=64512")])
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Closed60.approve","Epoch67.approve"),("Closed60.clear","Epoch67.clear"),
        ("long approval=System.nanoTime()-stamp;", """for (int i=0;i<live;i++)
            Fast65.bind(level,pos[i].above(),hoppers[i]);
        long approval=System.nanoTime()-stamp;"""),
        ("if (step==0 || step>=64","""Epoch67.select('C');
        Fast65.enabled=true;
        Fast65.skips=0;
        if (step==0 || step>=64"""),
        ("order,added,calls,signals\\n","order,added,calls,signals,label,mode,hits,skipped,empty,store\\n"),
        ("order,added,calls,signals})","""order,added,calls,signals,'C',Epoch67.live()?1:0,
                Epoch67.power,Epoch67.silent,Fast65.skips,Epoch67.store})""")])


def hashes():
    code={k:bench(k) for k in "PC"}
    code["fast"]=d.generated()["Fast65.java"]
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in code.items()}


def build(tmp,a,arm):
    folder=tmp/("stage"+arm)
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(bench(arm),encoding="utf8",newline="\n")
    java=[path,h.host.JAVA[1],s.PRESSURE]
    if arm=="P":
        return ref.jar(folder,a,java,["Tick49","Level49"])
    fast=folder/"Fast65.java"
    fast.write_text(d.generated()["Fast65.java"],encoding="utf8",newline="\n")
    return ref.jar(folder,a,[*java,fast,*d.CORE],d.MIXINS)


def annotated(rows,job):
    for t in s.annotated(rows,plan(job)):
        if job[-1]=="C":
            d.witness(t,"C",t["size"])
        else:
            check("empty" not in t,"unexpected reference instrumentation")
        yield t


def validate(rows,job):
    list(annotated(rows,job))



def costs(job):
    log=(lab.WORK/f"guard49-{job}.log").read_text(encoding="utf8",errors="replace")
    values=re.findall(r"^(CERT60|RELEASE60) (\d+) (\d+)\s*$",log,re.M)
    expected=[(kind,n) for n in SIZES for kind in ("CERT60","RELEASE60")] if job[-1]=="C" else []
    check([(k,int(n)) for k,n,v in values]==expected,"validation record")
    return [[k,int(n),int(v)] for k,n,v in values]


def run(out):
    import epoch67_report as guard
    guard.verify(guard.pressure(d.TRACE),"epoch67")
    meta=base.config(JOBS)
    meta.update(sources=sources(),generated=hashes(),plans={j:plan(j) for j in JOBS},warnings={},costs={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        jars={"A":old["A"],**{arm:build(tmp,old["A"],arm) for arm in "PC"}}
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        for job in JOBS:
            meta["warnings"][job]=s.execute(tmp,source,jars,job,out,plan,validate)
            meta["costs"][job]=costs(job)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
