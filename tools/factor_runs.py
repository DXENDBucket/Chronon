"""Experiment 25. Balanced 2x2 trial of palette reuse and precompression."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import queue_world as world
from queue_world import EXP, lab, t, fixed, ns

HERE=lab.ROOT/"experiments/25"
IO=lab.ROOT/"experiments/23"
PREV=lab.ROOT/"experiments/22"
SNAP=EXP/"snapshot.zip"
JAVA=[HERE/"Save15.java", IO/"Prep.java", IO/"Offer23.java", IO/"Overwrite.java",
      ns.EXP/"Sections.java", t.HOOK, t.EXP/"Terrain.java",
      PREV/"Contracts.java", PREV/"FileAccess.java", PREV/"Hooks.java", lab.ROOT/"experiments/20/FileClock.java",
      EXP/"Barrels.java", ns.EXP/"Tick18.java", lab.ROOT/"experiments/15/Clocks.java"]


def sources():
    files=[SNAP,*JAVA,*world.PREP,world.BASE,Path(__file__),Path(world.__file__),Path(fixed.__file__),
           Path(ns.__file__),Path(t.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",t.PREV]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def start(work,f,marker):
    log=lab.WORK/f"factor25-{f}-{marker}.log"
    print("Starting",f,marker,flush=True)
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,f"-Dchronon.fork={f}",f"-Dchronon.precompress={str(f>=0).lower()}",
                           f"-Dchronon.reuse={str(f>=0).lower()}","@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    if rc.returncode or text.count(marker+"_25")!=1 or "Failed to save" in text or \
            text.count("Failed to store chunk")!=(3 if f>=0 else 0) or \
            text.count("Failed to store chunk [32, 0]")!=(3 if f>=0 else 0):
        raise RuntimeError(log)


def check_input(out,f):
    # Compare every fork to the first one using its layout, independent of path.
    ref=f%2
    for p in range(4):
        values=[]
        for j in (ref,f):
            with (out/str(j)/f"writes{p}.csv").open() as stream:
                values.append([tuple(r[k] for k in ("row","x","z","full","palettes","zlib")) for r in csv.DictReader(stream)])
        if len(values[0])!=480 or len(values[1])!=480:
            raise ValueError(f"input count at forks {ref}/{f} phase {p}")
        for i,(a,b) in enumerate(zip(*values)):
            if a!=b:
                raise ValueError(f"submission mismatch at forks {ref}/{f} phase {p} write {i}: {a} vs {b}")


def run(out):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        with zipfile.ZipFile(SNAP) as archive:
            archive.extractall(root)
        measure(Path(root),out)


def measure(snapshot,out):
    java=t.runtime()
    before=sources()
    seed=json.loads((snapshot/"seed.json").read_text())
    if java!=seed["java"] or seed["properties"]!=t.PROPS or lab.manifest(snapshot/"world")!=seed["world"]:
        raise ValueError("world or runtime drift")
    if any(before[k]!=v for k,v in seed["sources"].items()):
        raise ValueError("world generator changed")
    with tempfile.TemporaryDirectory(dir=lab.WORK) as directory:
        tmp=Path(directory)
        probe,classes=world.build(tmp,JAVA,ns.MIXINS+["FileClock","FileAccess","Offer23","Use22"])
        meta=dict(seed=seed,sources=before,classes=classes,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for f in range(8):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,probe)
                shutil.copytree(snapshot/"world",work/"world")
                start(work,f,"FINISHED")
                folder=out/str(f)
                folder.mkdir()
                for p in work.glob("*.csv"):
                    shutil.copyfile(p,folder/p.name)
                shutil.copyfile(work/"contracts.txt",folder/"contracts.txt")
                if f>=2:
                    check_input(out,f)
                verify=work/"verify"
                fixed.instance(verify,probe)
                shutil.copytree(work/"checkpoint",verify/"world")
                shutil.copyfile(work/"verify.txt",verify/"verify.txt")
                start(verify,-1-f,"CHECKED")
                meta["checked"].append((work/"verify.txt").read_text())
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    args=p.parse_args()
    lab.WORK.mkdir(exist_ok=True)
    run(args.results)
