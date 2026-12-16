"""Experiment 27. Pair the original probe with two stream-write timers, without JFR."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import factor_runs as q
import file_runs as previous
from factor_runs import SNAP, lab, t, world, ns, fixed

EXP=lab.ROOT/"experiments/27"
EXTRA=[EXP/"TimedStream.java",EXP/"Narrow27.java",EXP/"StreamHooks.java"]
CHECK=EXP/"StreamCheck.java"
# Layout zero contains experiment 25's 262.93 ms observation (order 3021).
# Every order has a matched pair. Reverse the observer order for successive pairs.
FORKS=(6,6,0,0,4,4,2,2)
TRACE=(1,0,0,1,1,0,0,1)
MIXINS=ns.MIXINS+["FileClock","FileAccess","Offer23","Use22"]


def sources():
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in [Path(__file__),Path(previous.__file__),CHECK,*EXTRA]}}


def build(tmp,traced):
    tmp.mkdir()
    if not traced:
        return world.build(tmp,q.JAVA,MIXINS)
    return world.build(tmp,[*q.JAVA,*EXTRA],["Tick27",*MIXINS[1:],"Output27"])


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"stream27-{index}-{marker}.log"
    print("Starting",index,marker,"fork",f,"trace",TRACE[index] and not verify,flush=True)
    flags=[f"-Dchronon.fork={-1-f if verify else f}",f"-Dchronon.precompress={str(not verify).lower()}",
           f"-Dchronon.reuse={str(not verify).lower()}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=0 if verify else 3
    if (rc.returncode or text.count(marker+"_25")!=1 or "Failed to save" in text or
        text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [32, 0]")!=failures or
        text.count("STREAM27_FINISHED")!=(0 if verify else TRACE[index])):
        raise RuntimeError(log)


def check_stream(tmp):
    classes=tmp/"check"
    subprocess.run([lab.BIN/"javac","--release","21","-d",classes,EXTRA[0],CHECK],check=True)
    return subprocess.check_output([lab.BIN/"java","-cp",classes,"research.deadlines.StreamCheck",SNAP],text=True).strip()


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
        check=check_stream(tmp)
        print(check,flush=True)
        jars,classes=zip(*(build(tmp/str(i),i) for i in (0,1)))
        meta=dict(seed=seed,sources=before,classes=classes,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  forks=FORKS,trace=TRACE,stream_check=check,checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index,trace in enumerate(TRACE):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,jars[trace])
                shutil.copytree(snap/"world",work/"world")
                start(work,index,False)
                folder=out/str(index)
                folder.mkdir()
                for p in work.glob("*.csv"):
                    shutil.copyfile(p,folder/p.name)
                shutil.copyfile(work/"contracts.txt",folder/"contracts.txt")
                previous.check_inputs(out,index)
                verify=work/"verify"
                fixed.instance(verify,jars[0])
                shutil.copytree(work/"checkpoint",verify/"world")
                shutil.copyfile(work/"verify.txt",verify/"verify.txt")
                start(verify,index,True)
                meta["checked"].append((work/"verify.txt").read_text())
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    run(p.parse_args().results)
