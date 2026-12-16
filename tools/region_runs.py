"""Experiment 36. Preplanned sectors, external cleanup, and the local RegionFile implementation."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import release_runs as ref
from release_runs import lab,fixture,sync,execute,FLAGS

EXP=lab.ROOT/"experiments/36"
EXTRA=[EXP/k for k in ("Channel36.java","Region36.java","RegionCheck.java")]
FORKS=6
SEED="chronon-36-region"


def order(f):
    # Rotate the second measured Williams square by three to swap observers.
    def square(shift):
        return "".join(str((shift+x)%6) for x in (0,1,5,2,4,3))
    return square(f+1)+square(f)+square(f+3)


def sources():
    files=[*EXTRA,Path(__file__),Path(ref.__file__)]
    return {**ref.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp):
    original=ref.JAVA
    try:
        ref.JAVA=[*original,*EXTRA]
        return ref.compile_probe(tmp)
    finally:
        ref.JAVA=original


def run(out):
    java=lab.BIN/"java"
    times=ref.schedule()
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,seed=SEED,
              input=sync.fixture(),java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              logical=os.cpu_count(),platform=platform.platform(),python=platform.python_version(),
              times=fixture.sha(times),runs=[])
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        meta["region"]=fixture.prepare(tmp=tmp)
        (tmp/"times").write_bytes(times)
        args,classes,meta["libraries"]=build(tmp)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"@"+str(args)]
        prior=json.loads((ref.EXP/"runs/manifest.json").read_text())
        for name in ("flags","libraries","java","javac","input","region","times"):
            if meta[name]!=prior[name]:
                raise ValueError(name)
        meta["guards"]=subprocess.check_output([*cmd,"RegionCheck",tmp,tmp/"guards.csv"],
                            text=True,cwd=tmp,timeout=180).strip()
        if meta["guards"]!="REGION_CHECK 1440 24":
            raise ValueError(meta["guards"])
        out.mkdir(parents=True,exist_ok=False)
        (out/"guards.csv").write_bytes((tmp/"guards.csv").read_bytes())
        for f in range(FORKS):
            plan=order(f)
            print("Region",f,plan,flush=True)
            dest=out/str(f)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"Region36",directory,tmp,dest,str(f),plan,sync.FIXTURE],
                           cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith(f"REGION_OK {len(plan)} "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=f,order=plan,check=check))
        if meta["sources"]!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
