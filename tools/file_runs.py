"""Experiment 26. Replay identical inputs with and without detailed file diagnostics."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import factor_runs as q
from factor_runs import SNAP, lab, t, world, ns, fixed

EXP=lab.ROOT/"experiments/26"
EXTRA=[EXP/"Trace26.java",EXP/"TraceHooks.java"]
# Layout zero contains experiment 25's 262.93 ms observation (order 3021).
# Every order has a matched pair. Reverse the observer order for successive pairs.
FORKS=(6,6,0,0,4,4,2,2)
TRACE=(1,0,0,1,1,0,0,1)
MIXINS=ns.MIXINS+["FileClock","FileAccess","Offer23","Use22"]


def sources():
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in [Path(__file__),*EXTRA]}}


def build(tmp,traced):
    tmp.mkdir()
    if not traced:
        return world.build(tmp,q.JAVA,MIXINS)
    return world.build(tmp,[*q.JAVA,*EXTRA],["Tick26",*MIXINS[1:],"Create26","Open26"])


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"file26-{index}-{marker}.log"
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
        text.count("FILE_TRACE_FINISHED")!=(0 if verify else TRACE[index])):
        raise RuntimeError(log)


def check_inputs(out,index):
    for p in range(4):
        def signatures(folder):
            with (folder/f"writes{p}.csv").open() as stream:
                return [tuple(row[k] for k in ("row","x","z","full","palettes","zlib")) for row in csv.DictReader(stream)]
        ref=signatures(out/"0")
        if len(ref)!=480 or ref!=signatures(out/str(index)):
            raise ValueError(f"input mismatch {index}/{p}")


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
        jars,classes=zip(*(build(tmp/str(i),i) for i in (0,1)))
        meta=dict(seed=seed,sources=before,classes=classes,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  forks=FORKS,trace=TRACE,checked=[])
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
                check_inputs(out,index)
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
