"""Experiment 28. Randomized, complementary stream observation within each measured JVM."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import stream_runs as base
import factor_runs as q
import file_runs as previous
from factor_runs import SNAP, lab, t, world, ns, fixed

EXP=lab.ROOT/"experiments/28"
EXTRA=[base.EXTRA[0],EXP/"Switch28.java",EXP/"SwitchHooks.java"]
FORKS=base.FORKS
# One pre-drawn secrets.randbits(16), rendered as 16 binary digits in pair-major order.
# Freeze before measuring. Each bit chooses which JVM gets the inverted schedule.
BITS="1111101000100111"
# Rotation parity balances same vs changed neighbors by phase, path and pair.
ROTATIONS=("0123","1032","3210","2301")


def schedule(index,bits=BITS):
    pair=index//2
    result=""
    for phase,r in enumerate(ROTATIONS[pair]):
        flip=int(bits[pair*4+phase])^(index%2)
        result+="".join(str(flip^int("0011"[(i+int(r))%4])) for i in range(12))
    return result


MASKS=tuple(schedule(i) for i in range(8))


def sources():
    files=[Path(__file__),Path(base.__file__),Path(previous.__file__),base.CHECK,*EXTRA]
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp,traced):
    if not traced:
        return base.build(tmp,False)
    tmp.mkdir()
    return world.build(tmp,[*q.JAVA,*EXTRA],["Tick28",*base.MIXINS[1:],"Output28"])


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"crossover28-{index}-{marker}.log"
    print("Starting",index,marker,"fork",f,"mask",MASKS[index] if not verify else "-",flush=True)
    flags=[f"-Dchronon.fork={-1-f if verify else f}",f"-Dchronon.precompress={str(not verify).lower()}",
           f"-Dchronon.reuse={str(not verify).lower()}"]
    if not verify:
        flags.append("-Dchronon.mask="+MASKS[index])
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=0 if verify else 3
    if (rc.returncode or text.count(marker+"_25")!=1 or "Failed to save" in text or
        text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [32, 0]")!=failures or
        text.count("SWITCH28_FINISHED")!=int(not verify)):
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
        check=base.check_stream(tmp)
        print(check,flush=True)
        jars,classes=zip(*(build(tmp/str(i),i) for i in (0,1)))
        meta=dict(seed=seed,sources=before,classes=classes,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  forks=FORKS,bits=BITS,masks=MASKS,stream_check=check,checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index in range(8):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,jars[1])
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
    lab.WORK.mkdir(exist_ok=True)
    run(p.parse_args().results)
