"""Paired capacity runs with a prechecked fixed layout, including the cost to approve it."""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile

import notify60_contract as c
from notify60_contract import check,base,s,ref,lab,EXP
from scale59_runs import h

SIZES=(16384,32768,49152,55296,61440)
ORDER=("PC","CP","PC")
JOBS=[f"{i}A60{arm}" for i,pair in enumerate(ORDER) for arm in pair]


def plan(job):
    return [(f"n{n}",n,64,184) for n in SIZES]


def sources():
    return c.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(arm):
    if arm=="P":
        return s.generate()
    check(arm=="C","unsupported arm")
    return ref.replace(s.generate(),[
        ("grow(level);","""grow(level);
        long stamp=System.nanoTime();
        check(Closed60.approve(level,pos,live),"uncertified layout");
        long approval=System.nanoTime()-stamp;
        System.out.println("CERT60 "+live+" "+approval);"""),
        ("audit(server.overworld());","""long stamp60=System.nanoTime();
            Closed60.clear();
            long release60=System.nanoTime()-stamp60;
            System.out.println("RELEASE60 "+live+" "+release60);
            audit(server.overworld());""")
    ])


def hashes():
    return {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def build(tmp,a,arm):
    folder=tmp/("pair"+arm)
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(bench(arm),encoding="utf8",newline="\n")
    java=[path,h.host.JAVA[1],s.PRESSURE,c.CLOSED,c.MIXIN]
    return ref.jar(folder,a,java,["Tick49","Level49"]+(["Progress60"] if arm=="C" else []))


def validate(rows,job):
    list(s.annotated(rows,plan(job)))


def costs(job):
    log=(lab.WORK/f"guard49-{job}.log").read_text(encoding="utf8",errors="replace")
    values=re.findall(r"^(CERT60|RELEASE60) (\d+) (\d+)\s*$",log,re.M)
    expected=[(kind,n) for n in SIZES for kind in ("CERT60","RELEASE60")] if job[-1]=="C" else []
    check([(k,int(n)) for k,n,v in values]==expected,"validation record")
    return [[k,int(n),int(v)] for k,n,v in values]


def run(root):
    c.verify(root/"contract")
    meta=base.config(JOBS)
    meta.update(sources=sources(),generated=hashes(),plans={j:plan(j) for j in JOBS},warnings={},costs={},
                contract=lab.digest(root/"contract/manifest.json"))
    out=root/"runs"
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
    parser.add_argument("root",type=Path)
    run(parser.parse_args().root)
