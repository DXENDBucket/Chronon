"""Cold deployment, natural scheduling and separate no-guard jars. No per-operation counters."""
import argparse
import hashlib
from pathlib import Path
import tempfile
from unittest.mock import patch

import bits57_runs as b
import hopper52_runs as h
from bits57_runs import base,lab,check,m,ref

EXP=lab.ROOT/"experiments/58"
ORDER=("PSI","SIP","IPS")
JOBS=[f"{i}A58{k}" for i,group in enumerate(ORDER) for k in group]
FROZEN=b.EXP/"runs/manifest.json"
HOOKS={"P":[],"S":["Guard55"],"I":b.MIXINS}


def plan(job):
    feed=[("feed0",4096,32,129),("feed26",4096,32,129)]
    if job[0]=="1":
        feed.reverse()
    return [("idle",0,128,224),("sparse",64,64,160),*feed,("used",0,32,128)]


def sources():
    return b.sources() | h.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                       for p in (Path(__file__),FROZEN)}


def bench():
    return ref.replace(h.host.JAVA[0].read_text(encoding="utf8"),[
        ('phase.name.equals("feed")','phase.name.startsWith("feed")'),
        ('in[i].setItem(0,','in[i].setItem(phase.name.equals("feed26")?26:0,'),
        ('check(machines[i].isEmpty()', '''if (phase.name.equals("used")) {
                for (int j=0;j<27;j++)
                    check((in[i].getItem(j)!=ItemStack.EMPTY)==(j==0 || j==26),"used source");
            }
            check(machines[i].isEmpty()''')])


def scan():
    return ref.replace(ref.GUARD.read_text(encoding="utf8"),[
        ('import research.line.Gate55;',''),('        if (!Gate55.enabled) return;','')])


def hashes():
    return {k:hashlib.sha256(src.encode()).hexdigest() for k,src in {"bench":bench(),"scan":scan()}.items()}


def build(tmp,reference,code,arms):
    main=tmp/"Bench49.java"
    main.write_text(code,encoding="utf8",newline="\n")
    direct=tmp/"Guard55.java"
    direct.write_text(scan(),encoding="utf8",newline="\n")
    java=[main,h.host.JAVA[1],direct,*m.CORE,b.GUARD]
    result={}
    for k in arms:
        folder=tmp/("probe"+k)
        folder.mkdir()
        result[k]=ref.jar(folder,reference,java,["Tick49","Level49",*HOOKS[k]])
    return result


def validate(rows,job):
    list(h.annotated(rows,plan(job)))


def run(out):
    meta=base.config(JOBS)
    meta.update(sources=sources(),generated=hashes(),plans={j:plan(j) for j in JOBS})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        jars={"A":old["A"],**build(tmp,old["A"],bench(),HOOKS)}
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        for j in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                with patch.object(h.host,"plan",plan),patch.object(h.host,"validate",validate):
                    h.host.execute(Path(work),source,{"A":jars["A"],"time":jars[j[-1]]},j,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
