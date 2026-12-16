"""Experiment 43. Three paired in-process entity paths on isolated NeoForge servers."""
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


ORDERS=("012","021","102","120","201","210")
EXP=lab.ROOT/"experiments/43"
JAVA=[EXP/"Save15.java",EXP/"Access43.java",EXP/"Cache43.java",EXP/"Guard43.java",EXP/"Hooks43.java",
      lab.ROOT/"experiments/41/Trace41.java",world.EXP/"Barrels.java",ns.EXP/"Tick18.java"]
MIXINS=["Tick18","Entities41","Submit41","Encode41","Files41","Access43","Route43","Invalidate43"]


def sources():
    files=[SNAP,*JAVA,*world.PREP,world.BASE,Path(__file__),Path(q.__file__),Path(world.__file__),Path(fixed.__file__),
           Path(ns.__file__),Path(t.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",t.PREV]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def build(tmp,on):
    tmp.mkdir()
    return world.build(tmp,JAVA,MIXINS if on else ["Tick18"])


def start(work,index,verify):
    marker="RELOADED_43 512 57" if verify else "FINISHED_43"
    log=lab.WORK/f"host43-{index}-{marker.split()[0]}.log"
    on=not verify
    print("Starting",index,marker,"trace",on,flush=True)
    flags=[f"-Dchronon.verify={str(verify).lower()}",f"-Dchronon.fork={index}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=0 if verify else 2
    if (rc.returncode or text.count(marker)!=1 or "Failed to save" in text or
            text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [0, 0]")!=failures or
            text.count("GUARD43_OK 2")!=int(not verify)):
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
                fixed.instance(work,probe)
                shutil.copytree(snap/"world",work/"world")
                start(work,index,False)
                folder=out/str(index)
                folder.mkdir()
                for name in ("ticks.csv","writes.csv","records.gz","images.gz"):
                    shutil.copyfile(work/name,folder/name)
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
