"""Experiment 40. Repeat barrel edits with ordinary ticking, save requests and flushes."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import factor_runs as q
from factor_runs import SNAP,lab,t,world,ns,fixed


ORDERS=(1,0,0,1,1,0)
EXP=lab.ROOT/"experiments/40"
JAVA=[EXP/"Save15.java",EXP/"Trace40.java",world.EXP/"Barrels.java",ns.EXP/"Tick18.java"]
MIXINS=["Tick18","Check40","Request40","Pending40","Encode40","Disk40"]


def sources():
    files=[SNAP,*JAVA,*world.PREP,world.BASE,Path(__file__),Path(q.__file__),Path(world.__file__),Path(fixed.__file__),
           Path(ns.__file__),Path(t.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",t.PREV]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def build(tmp,on):
    tmp.mkdir()
    return world.build(tmp,JAVA,MIXINS if on else ["Tick18"])


def start(work,index,verify):
    marker="RELOADED_40 512" if verify else "FINISHED_40"
    log=lab.WORK/f"cadence40-{index}-{marker.split()[0]}.log"
    on=bool(ORDERS[index]) and not verify
    print("Starting",index,marker,"trace",on,flush=True)
    flags=[f"-Dchronon.trace={str(on).lower()}",f"-Dchronon.verify={str(verify).lower()}",f"-Dchronon.pair={index//2}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    if rc.returncode or text.count(marker)!=1 or "Failed to save" in text or "Failed to store chunk" in text:
        raise RuntimeError(log)


def run(out):
    java=t.runtime()
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as directory:
        tmp=Path(directory)
        snap=tmp/"snapshot"
        with zipfile.ZipFile(SNAP) as archive:
            archive.extractall(snap)
        seed=json.loads((snap/"seed.json").read_text())
        if java!=seed["java"] or seed["properties"]!=t.PROPS or lab.manifest(snap/"world")!=seed["world"]:
            raise ValueError("world or runtime drift")
        if any(before[k]!=v for k,v in seed["sources"].items()):
            raise ValueError("world generator changed")
        probe,classes=build(tmp/"measured",True)
        control,original=build(tmp/"control",False)
        meta=dict(seed=seed,sources=before,classes=classes,control=original,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  orders=ORDERS,checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index in range(len(ORDERS)):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,probe if ORDERS[index] else control)
                shutil.copytree(snap/"world",work/"world")
                start(work,index,False)
                folder=out/str(index)
                folder.mkdir()
                for name in ("changes","ticks","writes","disk"):
                    shutil.copyfile(work/(name+".csv"),folder/(name+".csv"))
                verify=work/"verify"
                fixed.instance(verify,control)
                shutil.copytree(work/"checkpoint",verify/"world")
                shutil.copyfile(work/"time.txt",verify/"time.txt")
                start(verify,index,True)
                meta["checked"].append((work/"time.txt").read_text())
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    lab.WORK.mkdir(exist_ok=True)
    run(p.parse_args().results)
