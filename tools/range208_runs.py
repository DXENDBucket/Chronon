"""Build the scoped-write adapter and collect paired independent hosts. No game files needed."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import subprocess
import tempfile

import fuse201_measure as base
from fuse201_runs import lab

EXP=lab.ROOT/"experiments/208"
JAVA=[EXP/"Invalidation.java"]
TEST=EXP/"ScopeTest.java"
BENCH=EXP/"Scope.java"
JOBS=[str(i)+arm for i,seq in enumerate(("FPWD","PWDF","DWFP")) for arm in seq]
FLAGS=base.FLAGS


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in [*JAVA,Path(__file__)]}


def inputs():
    return base.sources()|sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (BENCH,TEST)}


def build(tmp):
    classes,mods,jars=base.build(tmp)
    subprocess.run([lab.BIN/"javac","--release","21","-proc:none","-encoding","UTF-8","-cp",classes,
                    "-d",classes,*JAVA,BENCH,TEST],check=True)
    test=subprocess.check_output([lab.BIN/"java",*FLAGS,"-cp",classes,"ScopeTest",mods],text=True)
    return classes,mods,jars,test


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    version=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True)
    if 'version "21.' not in version or "WARMUPS=2;" not in base.FUSE.read_text(encoding="utf8"):
        raise ValueError("requires Java 21 and two warmups")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=version,os=platform.platform(),cpu=platform.processor(),flags=FLAGS,warmups=2,
              jobs=JOBS,sources=inputs())
    with tempfile.TemporaryDirectory(dir=lab.WORK) as td:
        tmp=Path(td)
        classes,mods,meta["jars"],test=build(tmp)
        print(test,flush=True)
        (out/"contract.txt").write_text(test,encoding="ascii",newline="\n")
        for j in JOBS:
            print("Starting",j,flush=True)
            subprocess.run([java,*FLAGS,f"-Xlog:gc:file={j}.log:uptimenanos,tags","-cp",classes,"Scope",mods,j],
                           cwd=tmp,check=True,timeout=120)
            for name,ext in (("ticks.csv",".csv.gz"), *((str(t)+".bin",f"-{t}.bin.gz") for t in (512,640,1024))):
                (out/(j+ext)).write_bytes(gzip.compress((tmp/j/name).read_bytes(),mtime=0))
            for key,ext in (("plan",".txt"),("cost",".csv")):
                (out/(j+"-"+key+ext)).write_bytes((tmp/j/(key+ext)).read_bytes())
            (out/(j+"-gc.txt")).write_text((tmp/(j+".log")).read_text(),encoding="ascii",newline="\n")
        if meta["sources"]!=inputs() or meta["jars"]!=lab.manifest(mods):
            raise ValueError("inputs changed during collection")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
