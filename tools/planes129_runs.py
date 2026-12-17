"""Four isolated JVMs, paired reference and bit-sliced progression, fixed-order callbacks."""
import argparse
import gzip
import json
import platform
import subprocess
import tempfile
from pathlib import Path

import lab
from line48_runs import check

EXP=lab.ROOT/"experiments/129"
JAVA=EXP/"Planes129.java"
JOBS=range(4)
FLAGS=["-Xms512m","-Xmx512m","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]
SCENES=("closed","aligned","scattered","mixed")


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (JAVA,Path(__file__))}


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(sources=sources(),flags=FLAGS,os=platform.platform(),runs=len(JOBS),
              base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True))
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        folder=Path(tmp)
        subprocess.run([lab.BIN/"javac","-encoding","UTF-8","--release","21","-d",folder,JAVA],check=True)
        for i in JOBS:
            work=folder/str(i)
            work.mkdir()
            subprocess.run([lab.BIN/"java",*FLAGS,"-cp",folder,"research.Planes129",str(i)],cwd=work,
                           check=True,timeout=180)
            (out/f"{i}.csv.gz").write_bytes(gzip.compress((work/"data.csv").read_bytes(),mtime=0))
            (out/f"{i}.txt").write_bytes((work/"trace.txt").read_bytes().replace(b"\r\n",b"\n"))
    check(sources()==meta["sources"],"drift")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
