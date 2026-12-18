"""Load the byte-column engine in the real double-module fixture, retaining the independent controller."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import gates131_runs as d
from gates131_runs import lab,b,check,ref

EXP=lab.ROOT/"experiments/136"
BASE=d.build
SOURCE=d.sources


def sources():
    return SOURCE()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                     (Path(__file__),EXP/"Matrix.java",EXP/"Exercise.java")}


def build(root):
    jars,host,mods=BASE(root)
    source=ref.generated(root,d.EXP/"mod/Press.java",[
        ("private Engine state;","private Matrix state;"),("new Engine(","new Matrix(")])
    dest=root/"matrix"
    args=[lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8"]
    subprocess.run([*args,"-cp",host,"-d",dest,d.EXP/"mod/Engine.java",EXP/"Matrix.java",source],check=True)
    mod=root/"matrix.jar"
    b.jar(mod,dest,{"META-INF/services/chronon.host.TickModule":b"line.Press\n"})
    baseline=json.loads((d.EXP/"runs/manifest.json").read_text())
    check(lab.digest(mods[1])==baseline["modules"]["gate.jar"] and
          lab.digest(host)==baseline["host"] and lab.digest(mods[0])==baseline["modules"]["mod.jar"],"ABI")
    test=root/"tests"
    cp=os.pathsep.join(map(str,[host,mod,test]))
    subprocess.run([*args,"-cp",cp,"-d",test,EXP/"Exercise.java"],check=True)
    raw=subprocess.check_output([lab.BIN/"java","-cp",cp,"line.Exercise"],cwd=root)
    (root/"exercise.txt").write_bytes(raw.replace(b"\r\n",b"\n"))
    # P is still 131's scalar Engine. Load only this one production provider beside the old gate.
    return jars,host,[mod,mods[1]]


def run(out):
    def modules(root):
        answer=build(root)
        (out/"exercise.txt").write_bytes((root/"exercise.txt").read_bytes())
        return answer

    # The original harness emits to the requested output and starts a fresh local world per job.
    with patch.multiple(d,build=modules,sources=sources):
        d.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
