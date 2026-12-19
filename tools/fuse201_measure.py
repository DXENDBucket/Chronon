"""Measure the standalone 193 host with four separately compiled 201 providers."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import subprocess
import tempfile

import fuse201_runs as spi
from fuse201_runs import EXP,lab

OWNER=lab.ROOT/"experiments/193/Owner.java"
FUSE=EXP/"Fuse.java"
TEST=EXP/"ContractTest.java"
JOBS=[str(i)+arm for i,seq in enumerate(("LJD","JDL","DLJ")) for arm in seq]
RESUME={"coldL":"0D","coldJ":"0L","coldD":"0J"}
FLAGS=["-Xms512m","-Xmx512m","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]


def sources():
    other=(Path(__file__),OWNER,FUSE,TEST,Path(lab.__file__),lab.ROOT/"tools/vanilla127_build.py")
    return spi.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in other}


def build(tmp):
    classes=tmp/"classes"
    api=tmp/"api"
    mods=tmp/"modules"
    compiler=[lab.BIN/"javac","--release","21","-proc:none","-encoding","UTF-8"]
    subprocess.run([*compiler,"-d",api,spi.JAVA[0]],check=True)
    jars=spi.modules(mods,api)
    subprocess.run([*compiler,"-d",classes,*spi.JAVA,OWNER,FUSE,TEST],check=True)
    return classes,mods,jars


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    version=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True)
    if 'version "21.' not in version or "WARMUPS=2;" not in FUSE.read_text(encoding="utf8"):
        raise ValueError("requires Java 21 and two warmups")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=version,os=platform.platform(),cpu=platform.processor(),flags=FLAGS,warmups=2,
              jobs=JOBS,restarts=RESUME,sources=sources())
    with tempfile.TemporaryDirectory(dir=lab.WORK) as td:
        tmp=Path(td)
        classes,mods,meta["jars"]=build(tmp)
        tests=subprocess.check_output([java,*FLAGS,"-cp",classes,"ContractTest",mods],text=True)
        print(tests,flush=True)
        (out/"contract.txt").write_text(tests,encoding="ascii",newline="\n")
        for j in JOBS+list(RESUME):
            print("Starting",j,flush=True)
            start=[tmp/RESUME[j]/"512.bin"] if j in RESUME else []
            subprocess.run([java,*FLAGS,f"-Xlog:gc:file={j}.log:uptimenanos,tags","-cp",classes,"Fuse",mods,
                            j[-1],j,*start],cwd=tmp,check=True,timeout=120)
            for name,ext in (("ticks.csv",".csv.gz"),("512.bin","-512.bin.gz"),("1024.bin","-1024.bin.gz")):
                if name=="512.bin" and start: continue
                (out/(j+ext)).write_bytes(gzip.compress((tmp/j/name).read_bytes(),mtime=0))
            (out/(j+"-cost.csv")).write_bytes((tmp/j/"cost.csv").read_bytes())
            (out/(j+"-plan.txt")).write_bytes((tmp/j/"plan.txt").read_bytes())
            (out/(j+"-gc.txt")).write_text((tmp/(j+".log")).read_text(),encoding="ascii",newline="\n")
        if meta["sources"]!=sources() or meta["jars"]!=lab.manifest(mods):
            raise ValueError("inputs changed during collection")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
