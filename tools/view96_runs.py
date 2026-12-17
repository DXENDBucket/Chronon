"""Exercise reentrant events, order and the exact suffix used when a callback revokes eligibility."""
import argparse
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch

import term95_runs as d
from term95_runs import lab,ref,h,check,f

EXP=lab.ROOT/"experiments/96"
JOBS=["0A96P","0A96C"]
JAVA=[EXP/"Hopper96.java",EXP/"Time96.java"]


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (Path(__file__),*JAVA,EXP/"Bench49.java")}


def plan(job):
    return [("direct" if job[-1]=="C" else "host",1024,0,41)]


def bench():
    return (EXP/"Bench49.java").read_text(encoding="utf8")


def build(tmp,a,source,java,mix):
    jar=ref.jar

    def include(folder,mod,files,mixins):
        return jar(folder,mod,[*files,*java],[*mixins,*mix])

    with patch.object(ref,"jar",include):
        return d.old.d.x.tuned(tmp/"view",a,source,False,True)


def validate(rows,job):
    check([(t["step"],t["id"]) for t in rows]==[(k,i) for k in range(41) for i in range(8)],"order")


def collect(out,jobs,stages,src,source,files,mixins,verify):
    meta=f.base.config(jobs)
    meta.update(sources=src,generated=hashlib.sha256(source.encode()).hexdigest(),
                plans={j:stages(j) for j in jobs})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        snapshot,old=f.base.setup(tmp)
        a=old["A"]
        probe=build(tmp,a,source,files,mixins)
        meta["jars"]={"A":lab.digest(a),"time":lab.digest(probe)}
        for j in jobs:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                with patch.object(h.host,"plan",stages),patch.object(h.host,"validate",verify):
                    h.host.execute(Path(work),snapshot,{"A":a,"time":probe},j,out)
    f.base.finish(meta,out)


def run(out):
    collect(out,JOBS,plan,sources(),bench(),[*d.JAVA,*JAVA],[*d.HOOKS,"Hopper96"],validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
