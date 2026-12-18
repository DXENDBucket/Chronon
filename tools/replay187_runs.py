"""Measure a Java 21 standalone host with no Minecraft runtime or trace input."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import subprocess
import tempfile

import lab

EXP=lab.ROOT/"experiments/187"
JAVA=EXP/"Replay.java"
TEST=EXP/"ReplayTest.java"
JOBS=[str(pair)+arm for pair,order in enumerate(("SIF","IFS","FSI")) for arm in order]
FLAGS=["-Xms512m","-Xmx512m","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]
LAPS=3


def sources():
    return {f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in (JAVA,TEST,Path(__file__),Path(lab.__file__))}


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    version=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True)
    if 'version "21.' not in version or f"WARMUPS={LAPS};" not in JAVA.read_text(encoding="utf8"):
        raise ValueError("expected Java 21 and three warmups")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=version,os=platform.platform(),cpu=platform.processor(),flags=FLAGS,warmups=LAPS,
              jobs=JOBS,sources=sources())
    with tempfile.TemporaryDirectory(dir=lab.WORK) as td:
        tmp=Path(td)
        subprocess.run([lab.BIN/"javac","--release","21","-d",tmp,JAVA,TEST],check=True)
        subprocess.run([java,*FLAGS,"-cp",tmp,"ReplayTest"],check=True)
        for j in JOBS:
            print("Starting",j,flush=True)
            subprocess.run([java,*FLAGS,"-Xlog:gc:file=gc.log:uptimenanos,tags","-cp",tmp,"Replay",j[-1],j],
                           cwd=tmp,check=True,timeout=90)
            for name,ext in (("cut.bin",".bin.gz"),("trace.csv",".csv.gz")):
                (out/(j+ext)).write_bytes(gzip.compress((tmp/j/name).read_bytes(),mtime=0))
            (out/(j+"-cost.csv")).write_bytes((tmp/j/"cost.csv").read_bytes())
            (out/(j+"-gc.txt")).write_text((tmp/"gc.log").read_text(),encoding="ascii",newline="\n")
    if sources()!=meta["sources"]:
        raise ValueError("sources changed while running")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
