"""Experiment 37. Recoverable frames on the captured inline region, followed by full export."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import region_runs as previous
import release_runs as ref
from release_runs import lab,fixture,sync,execute,FLAGS

EXP=lab.ROOT/"experiments/37"
EXTRA=[EXP/k for k in ("Wal37.java","Replay37.java","WalCheck.java")]
FORKS=8


def order(f):
    def square(shift):
        return "".join(str((shift+x)%4) for x in (0,1,3,2))
    return square(f+1)+square(f)+square(f+2)


def sources():
    files=[*EXTRA,Path(__file__),Path(previous.__file__)]
    return {**previous.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp):
    original=ref.JAVA
    try:
        ref.JAVA=[*original,*previous.EXTRA,*EXTRA]
        return ref.compile_probe(tmp)
    finally:
        ref.JAVA=original


def run(out):
    java=lab.BIN/"java"
    times=ref.schedule()
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,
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
        out.mkdir(parents=True,exist_ok=False)
        meta["guards"]=subprocess.check_output([*cmd,"WalCheck",tmp,out],text=True,cwd=tmp,timeout=180).strip()
        if meta["guards"]!="WAL_CHECK 325 2592 162 162":
            raise ValueError(meta["guards"])
        for f in range(FORKS):
            plan=order(f)
            print("WAL",f,plan,flush=True)
            dest=out/str(f)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"Replay37",directory,tmp,dest,plan],
                           cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith(f"WAL_OK {len(plan)} "):
                    raise ValueError(check)
                example=dest/"delta.wal"
                if f==0:
                    example.rename(out/example.name)
                elif example.read_bytes()==(out/example.name).read_bytes():
                    example.unlink()
                else:
                    raise ValueError("unstable delta")
                meta["runs"].append(dict(fork=f,order=plan,check=check))
        if meta["sources"]!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
