"""Experiment 18. First save, checkpoint reload, save again and verify inventory."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import terrain as t
from terrain import lab

EXP=lab.ROOT/"experiments/18"
SNAP=t.EXP/"snapshot.zip"
SOURCES=[EXP/"Save15.java",EXP/"Sections.java",EXP/"Tick18.java",t.HOOK,t.EXP/"Terrain.java",
         lab.ROOT/"experiments/15/Clocks.java"]
MIXINS=["Tick18","SectionHooks","SaveClock","LevelClock","MapClock","SerializeClock","DataClock",
        "PlayersClock","SubmitClock","StorageClock"]
ORDER=["RAW","REUSE","REUSE","RAW","RAW","REUSE"]


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
            [*SOURCES,SNAP,Path(__file__),Path(t.__file__),Path(lab.__file__),lab.ROOT/"tools/lab.py",t.PREV]}


def build(tmp):
    old=t.BENCH
    try:
        t.BENCH=SOURCES
        original,classes=t.build(tmp,False)
    finally:
        t.BENCH=old
    probe=tmp/"natural.jar"
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(probe,"w") as jar:
        for name in src.namelist():
            data=src.read(name)
            if name.endswith(".mixins.json"):
                config=json.loads(data)
                config["mixins"]=MIXINS
                data=json.dumps(config).encode()
            jar.writestr(name,data)
    return probe,classes


def launch(work,stage,f,mode):
    print("Start",f,mode,stage,flush=True)
    log=lab.WORK/f"natural18-{f}-{stage}.log"
    args=[f"-Dchronon.stage={stage}",f"-Dchronon.fork={f}",f"-Dchronon.mode={mode}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*args,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=240)
    text=log.read_text(encoding="utf8",errors="replace")
    marker="VERIFIED_18" if stage==2 else "SAVED_18"
    if rc.returncode or text.count(marker)!=1 or "Failed to save" in text:
        raise RuntimeError(log)


def cycle(out,f,mode,probe):
    with tempfile.TemporaryDirectory(dir=lab.WORK,prefix="save18-") as directory:
        tmp=Path(directory)
        for stage in range(3):
            work=tmp/str(stage)
            shutil.copytree(lab.LIBRARIES,work/"libraries")
            shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
            (work/"server.properties").write_text(t.PROPS,encoding="ascii")
            (work/"mods").mkdir()
            shutil.copyfile(probe,work/"mods"/probe.name)
            if stage==0:
                with zipfile.ZipFile(SNAP) as z:
                    z.extractall(work)
                if lab.manifest(work/"world")!=json.loads((work/"seed.json").read_text())["world"]:
                    raise ValueError("snapshot mismatch")
                if (work/"world/region/r.6.6.mca").exists():
                    raise ValueError("already generated")
            else:
                prev=tmp/str(stage-1)
                shutil.copytree(prev/"checkpoint",work/"world")
                shutil.copyfile(prev/"time.txt",work/"time.txt")
            launch(work,stage,f,mode)
            if stage<2:
                folder=out/f"{f}-{stage}"
                folder.mkdir()
                for name in ("tick.csv","writes.csv","local.csv"):
                    shutil.copyfile(work/name,folder/name)
                print((folder/"tick.csv").read_text().splitlines()[1],flush=True)
    return True


def run(out):
    java=t.runtime()
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        probe,classes=build(Path(tmp))
        meta=dict(sources=before,java=java,classes=classes,logical=os.cpu_count(),properties=t.PROPS,
                  flags=lab.FLAGS,order=ORDER,verified=[],
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip())
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for f,mode in enumerate(ORDER):
            meta["verified"].append(cycle(out,f,mode,probe))
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    run(parser.parse_args().results)
