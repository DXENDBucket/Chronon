"""Run four rotated save sequences on the same isolated natural world."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import queue_world as world
from queue_world import EXP, lab, t, fixed, ns

JAVA=[EXP/"Save15.java",EXP/"Barrels.java",ns.EXP/"Tick18.java",lab.ROOT/"experiments/15/Clocks.java"]


def sources():
    files=[*JAVA,*world.PREP,world.BASE,Path(__file__),Path(world.__file__),Path(fixed.__file__),
           Path(ns.__file__),Path(t.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",t.PREV]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def run(snapshot,out):
    java=t.runtime()
    before=sources()
    seed=json.loads((snapshot/"seed.json").read_text())
    if java!=seed["java"] or seed["properties"]!=t.PROPS or lab.manifest(snapshot/"world")!=seed["world"]:
        raise ValueError("world or runtime drift")
    if any(before[k]!=v for k,v in seed["sources"].items()):
        raise ValueError("world generator changed")
    with tempfile.TemporaryDirectory(dir=lab.WORK) as directory:
        tmp=Path(directory)
        probe,classes=world.build(tmp,JAVA,[m for m in ns.MIXINS if m!="SectionHooks"])
        meta=dict(seed=seed,sources=before,classes=classes,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for f in range(4):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,probe)
                shutil.copytree(snapshot/"world",work/"world")
                world.start(work,f,"FINISHED")
                folder=out/str(f)
                folder.mkdir()
                for p in work.glob("*.csv"):
                    shutil.copyfile(p,folder/p.name)
                verify=work/"verify"
                fixed.instance(verify,probe)
                shutil.copytree(work/"checkpoint",verify/"world")
                shutil.copyfile(work/"verify.txt",verify/"verify.txt")
                world.start(verify,-1-f,"CHECKED")
                meta["checked"].append((work/"verify.txt").read_text())
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot",type=Path)
    p.add_argument("results",type=Path)
    args=p.parse_args()
    run(args.snapshot,args.results)
