"""Experiment 21. Isolated RegionFile replay followed by a new server reading a saved region."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import capacity_report as prev
from capacity_runs import lab, t, fixed, world, EXP, SNAP

HERE=lab.ROOT/"experiments/21"
RAW=lab.ROOT/"experiments/20/runs"
JAVA=[HERE/"Pipeline.java",HERE/"Bench21.java",HERE/"Replay21.java",EXP/"Barrels.java"]
REGION="r.6.6.mca"


def sources():
    files=[*JAVA,Path(__file__),SNAP,t.PREV,RAW/"manifest.json",Path(prev.__file__),
           Path(prev.q.__file__),Path(world.__file__),Path(fixed.__file__),Path(t.__file__),
           Path(world.ns.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",lab.ROOT/"tools/queue_report.py"]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def trace(f,scene):
    p=prev.ORDERS[f].index(scene)
    rows=prev.read(RAW/str(f)/f"writes{p}.csv")
    return [(w["row"],w["request"]-rows[0]["request"],w["x"],w["z"]) for w in rows]


def start(work,f):
    log=lab.WORK/f"pipeline21-{f}.log"
    print("Starting",f,flush=True)
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,f"-Dchronon.fork={f}","@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    marker=f"DONE21 {f}" if f>=0 else f"RELOAD21 {-1-f}"
    if rc.returncode or text.count(marker)!=1 or "Failed to save" in text:
        raise RuntimeError(log)


def run(out):
    java=t.runtime()
    prev.provenance(RAW)
    before=sources()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        probe,classes=world.build(tmp,JAVA,["Replay21"])
        meta=dict(java=java,sources=before,classes=classes,flags=lab.FLAGS,properties=t.PROPS,
                  logical=os.cpu_count(),checked=[],
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip())
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        with zipfile.ZipFile(SNAP) as z:
            z.extractall(tmp)
        if lab.manifest(tmp/"world")!=json.loads((tmp/"seed.json").read_text())["world"]:
            raise ValueError("world drift")
        for f in range(4):
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                for stage in range(2):
                    path=work/str(stage)
                    fixed.instance(path,probe)
                    shutil.copytree(tmp/"world",path/"world")
                    (path/"fixture").mkdir()
                    shutil.copyfile(tmp/"world/region"/REGION,path/"fixture"/REGION)
                    for scene in (32,40,-24):
                        (path/f"trace{scene}.csv").write_text("".join(
                            ",".join(map(str,row))+"\n" for row in trace(f,scene)),encoding="ascii")
                    if stage:
                        shutil.copyfile(work/"0/reload.mca",path/"world/region"/REGION)
                        start(path,-1-f)
                        meta["checked"].append(dict(fork=f,mode=f%3,sha256=lab.digest(work/"0/reload.mca")))
                    else:
                        start(path,f)
                        (out/str(f)).mkdir()
                        for name in ("timings.csv","runs.csv"):
                            shutil.copyfile(path/name,out/str(f)/name)
        if before!=sources():
            raise ValueError("measured sources changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    run(parser.parse_args().out)
