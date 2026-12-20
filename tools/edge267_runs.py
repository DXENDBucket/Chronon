"""Repeat #264 while retaining all eight new level chunks before their first world tick."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import seam264_runs as d
from seam264_runs import base,lab

EXP=lab.ROOT/"experiments/267"
JAVA=EXP/"Edge.java"
ORIGINAL=d.sources
SNAP=d.snapshot
NEIGHBOURS=[(x,z) for x,z in d.GRID if (x,z)!=(511,1)]


def sources():
    return ORIGINAL()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                        for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def agent(work):
    jar=work/"edge.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
                        "-d",tmp,JAVA,d.JAVA,d.b.JAVA,d.p.JAVA],check=True)
        base.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Edge\r\n\r\n"})
    return jar


def snapshot(world,out,j):
    SNAP(world,out,j)
    if j=="cold":return
    for x,z in NEIGHBOURS:
        f=world.parent/f"edge-{x}-{z}.gz"
        shutil.copyfile(f,out/(j+"-"+f.name))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","seed"):parser.add_argument(name,type=Path)
    parser.add_argument("--port",type=int,default=25267)
    args=parser.parse_args()
    with patch.object(d,"sources",sources),patch.object(d,"compile_agent",agent),patch.object(d,"snapshot",snapshot):
        d.run(args.output.resolve(),args.work.resolve(),args.seed.resolve(),args.port)
