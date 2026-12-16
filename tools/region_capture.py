"""Recreate experiment 26 window 0 in a private server and retain the region before and after it."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import file_runs as f
from file_runs import lab

REGION=Path("region/r.6.6.mca")
REF=f.EXP/"runs/0"


def signature(path):
    with path.open() as source:
        return [tuple(t[k] for k in ("row","x","z","full","palettes","zlib"))
                for t in csv.DictReader(source)]


def start(work,verify,out):
    mark="CHECKED" if verify else "FINISHED"
    flag="false" if verify else "true"
    log=out/(mark+".log")
    print("Isolated host",mark,flush=True)
    with log.open("wb") as file:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,f"-Dchronon.fork={-7 if verify else 6}",
            "-Dchronon.precompress="+flag,"-Dchronon.reuse="+flag,"@"+lab.ARGS.as_posix(),"nogui"],
            cwd=work,stdout=file,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=240)
    data=log.read_text(encoding="utf8",errors="replace")
    expected=0 if verify else 3
    if (rc.returncode or data.count(mark+"_25")!=1 or "Failed to save" in data or
        data.count("Failed to store chunk")!=expected or data.count("Failed to store chunk [32, 0]")!=expected):
        raise ValueError(log)


def run(out):
    java=f.t.runtime()
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        original,*rest=f.q.JAVA
        code=original.read_text(encoding="utf8")
        anchor="        if (tick<FIRST) return;"
        if code.count(anchor)!=1 or code.count("WINDOWS=4")!=1:
            raise ValueError("probe mismatch")
        code=code.replace("WINDOWS=4","WINDOWS=1").replace(anchor,
            '        if (tick==FIRST-1) Files.copy(Path.of("world/region/r.6.6.mca"),Path.of("before.mca"));\n'+anchor)
        probe=tmp/"Save15.java"
        probe.write_text(code,encoding="utf8",newline="\n")
        jar,classes=f.world.build(tmp,[probe,*rest],f.MIXINS)
        work=tmp/"instance"
        f.fixed.instance(work,jar)
        with zipfile.ZipFile(f.SNAP) as z:
            z.extractall(work)
        seed=json.loads((work/"seed.json").read_text())
        if java!=seed["java"] or f.t.PROPS!=seed["properties"] or lab.manifest(work/"world")!=seed["world"]:
            raise ValueError("snapshot or runtime changed")
        start(work,False,out)
        for name,path in [("before.mca",work/"before.mca"),("after.mca",work/"checkpoint"/REGION),
                          ("writes.csv",work/"writes0.csv"),("verify.txt",work/"verify.txt")]:
            shutil.copyfile(path,out/name)
        rows=signature(out/"writes.csv")
        if len(rows)!=480 or rows!=signature(REF/"writes0.csv"):
            raise ValueError("changed payload or order")
        check=tmp/"check"
        f.fixed.instance(check,jar)
        shutil.copytree(work/"checkpoint",check/"world")
        shutil.copyfile(out/"verify.txt",check/"verify.txt")
        start(check,True,out)
        meta=dict(java=java,flags=lab.FLAGS,properties=f.t.PROPS,classes=classes,sources=f.sources(),
                  capture=lab.digest(Path(__file__)),generated=lab.digest(probe),matched=len(rows),
                  verify=(out/"verify.txt").read_text(),checked=True,
                  files={name:lab.digest(out/name) for name in ("before.mca","after.mca","writes.csv")})
        (out/"capture.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")
        print("Rebuilt",len(rows),"verified writes and reloaded checkpoint")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
