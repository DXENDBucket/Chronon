"""Build a second copy of the identical server trial, substituting only slot 1."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile

import deadlines as lab
from deadlines import EXP, ROOT, WORK, HOST, BIN, JAR, LIBRARIES, NF, digest, manifest

WHEEL = EXP/"Wheel.java"
FIRST = EXP/"results"


def sources():
    return {**lab.sources(), **{p.relative_to(ROOT).as_posix():digest(p)
            for p in (Path(__file__), WHEEL, FIRST/"manifest.json")}}


def variant(name, code):
    # Explicit single-site substitutions keep the measured experiment-13 sources immutable.
    edits = {
        "DeadlineRun.java":[
            ("final String[] words;", "final String[] words;\n    final Wheel wheel=new Wheel(N);"),
            ("new Switching(PATHS[i],N,trace)", "new Switching(i==1 ? Switching.Policy.SCAN : PATHS[i],N,trace)"),
            ("int k=writes();", "int k=writes();\n        if (path==1) { wheel.step(w,f,k); return; }")],
        "Oracle.java":[
            ("Check.queue(w,pending,next);",
             "if (p.path==1) p.wheel.check(w,pending,next); else Check.queue(w,pending,next);")],
        "Server13.java":[
            ("a[16]=w.clock==null", "a[16]=run.path==1 ? run.wheel.pending : w.clock==null"),
            ("long next=w.clock==null", "long next=run.path==1 ? run.wheel.next(w.tick) : w.clock==null")],
    }
    for old,new in edits.get(name,[]):
        if code.count(old)!=1:
            raise ValueError((name,old))
        code=code.replace(old,new)
    return code


def compile_variant(tmp, server):
    classes=tmp/"classes"
    classes.mkdir()
    files=[]
    for src in [*(lab.SOURCES if server else lab.SOURCES[:4]),WHEEL]:
        code=variant(src.name,src.read_text(encoding="utf8"))
        if src in lab.CORE:
            code="package research.deadlines;\n"+code
        dest=tmp/src.name
        dest.write_text(code,encoding="utf8",newline="\n")
        files.append(dest)
    cp=[JAR]
    if server:
        cp.append(LIBRARIES/NF.relative_to("libraries")/"neoforge-21.1.228-server.jar")
        cp.extend(p for p in sorted(LIBRARIES.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    args=["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-cp",os.pathsep.join(map(str,cp)),*files]
    argfile=tmp/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([BIN/"javac","@"+str(argfile)],check=True)
    subprocess.run([BIN/"java","-cp",str(classes)+os.pathsep+str(JAR),"research.deadlines.Wheel"],check=True)
    return classes


def run(out):
    original=json.loads((FIRST/"manifest.json").read_text())
    expected=gzip.decompress((FIRST/"reference.csv.gz").read_bytes())
    if original["sources"]!=lab.sources():
        raise ValueError("first trial sources changed")
    if out and "eula=true" not in (HOST/"eula.txt").read_text().splitlines():
        raise RuntimeError("requires accepted server installation")
    WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        tmp=Path(temp)
        before=sources()
        classes=compile_variant(tmp,bool(out))
        raw=lab.oracle(tmp,classes)
        if raw.splitlines()!=expected.splitlines():
            raise ValueError("reference drift")
        if not out:
            return
        if (manifest(LIBRARIES)!=original["libraries"] or
                subprocess.check_output([BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)!=original["java"]):
            raise ValueError("runtime drift")
        out.mkdir(parents=True,exist_ok=False)
        probe=lab.probe_jar(tmp,classes)
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                  sources=before,classes=manifest(classes),probe=digest(probe),flags=lab.FLAGS,
                  properties=lab.PROPS,reference=digest(FIRST/"reference.csv.gz"))
        table=lab.reference(expected)
        meta["init_bytes"]=[lab.launch(out,f,probe,table) for f in range(3)]
        if before!=sources():
            raise ValueError("sources changed")
        meta["files"]={p.name:digest(p) for p in sorted(out.iterdir())}
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path,nargs="?")
    run(parser.parse_args().out)
