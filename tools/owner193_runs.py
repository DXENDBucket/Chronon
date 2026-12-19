"""Run six independent Java 21 host pairs, then cross-load active, drained and decorated states."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import lab

EXP=lab.ROOT/"experiments/193"
JAVA=EXP/"Owner.java"
JOBS=[str(i)+arm for i,row in enumerate(("AB","BA","AB","BA","BA","AB")) for arm in row]
CUTS=(512,1024,1153)
RESUME={f"{k}{a}":("0"+b,k) for k in CUTS for a,b in ("AB","BA")}
FLAGS=["-Xms512m","-Xmx512m","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (JAVA,Path(__file__),Path(lab.__file__))}


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    version=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True)
    if 'version "21.' not in version or "WARMUPS=3;" not in JAVA.read_text(encoding="utf8"):
        raise ValueError("requires Java 21 and three warmups")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=version,os=platform.platform(),cpu=platform.processor(),flags=FLAGS,warmups=3,
              jobs=JOBS,restarts=list(RESUME),sources=sources())
    with tempfile.TemporaryDirectory(dir=lab.WORK) as td:
        tmp=Path(td)
        subprocess.run([lab.BIN/"javac","--release","21","-d",tmp,JAVA],check=True)
        for j in JOBS+list(RESUME):
            print("Starting",j,flush=True)
            start=[]
            if j in RESUME:
                source,k=RESUME[j]
                start=[tmp/source/f"{k}.bin"]
            subprocess.run([java,*FLAGS,f"-Xlog:gc:file={j}.log:uptimenanos,tags","-cp",tmp,
                            "Owner",j[-1],j,*start],cwd=tmp,check=True,timeout=120)
            (out/(j+".csv.gz")).write_bytes(gzip.compress((tmp/j/"ticks.csv").read_bytes(),mtime=0))
            (out/(j+"-cost.csv")).write_bytes((tmp/j/"cost.csv").read_bytes())
            (out/(j+"-gc.txt")).write_text((tmp/(j+".log")).read_text(),encoding="ascii",newline="\n")
            for cut in sorted((tmp/j).glob("*.bin")):
                (out/f"{j}-{cut.name}.gz").write_bytes(gzip.compress(cut.read_bytes(),mtime=0))
    if meta["sources"]!=sources(): raise ValueError("changed while running")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
