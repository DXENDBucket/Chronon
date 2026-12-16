"""Experiment 38. Replay repeated updates with and without intermediate visibility."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import wal_runs as previous
import release_runs as ref
from release_runs import lab,fixture,sync,execute,FLAGS

EXP=lab.ROOT/"experiments/38"
EXTRA=[EXP/k for k in ("Trace38.java","Fold38.java","Mailbox38.java")]
FIELDS=previous.EXP/"fields.csv"
FORKS=8
SIZES=(480,360,240,120,80,40)


def order(f):
    # Each scale gets two four-arm Williams squares across processes.
    perm=(0,1,5,2,4,3)
    scales=[SIZES[(f+k)%6] for k in perm]
    def block(n,shift):
        return str(n)+"-"+"".join(str((j+shift)%4) for j in (0,1,3,2))
    return ",".join([block(120,f+1),*(block(n,f+SIZES.index(n)) for n in scales)])


def sources():
    files=[*EXTRA,FIELDS,Path(__file__),Path(previous.__file__)]
    return {**previous.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp):
    original=ref.JAVA
    try:
        ref.JAVA=[*original,*previous.previous.EXTRA,*previous.EXTRA,*EXTRA]
        return ref.compile_probe(tmp)
    finally:
        ref.JAVA=original


def run(out):
    java=lab.BIN/"java"
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,
              input=sync.fixture(),java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              logical=os.cpu_count(),platform=platform.platform(),python=platform.python_version(),
              runs=[])
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        meta["region"]=fixture.prepare(tmp=tmp)
        (tmp/"fields.csv").write_bytes(FIELDS.read_bytes())
        args,classes,meta["libraries"]=build(tmp)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"@"+str(args)]
        prior=json.loads((previous.EXP/"runs/manifest.json").read_text())
        for name in ("flags","libraries","java","javac","input","region"):
            if meta[name]!=prior[name]:
                raise ValueError(name)
        out.mkdir(parents=True,exist_ok=False)
        meta["guards"]=subprocess.check_output([*cmd,"Mailbox38",tmp,out/"mailbox.csv"],
                             text=True,cwd=tmp,timeout=180).strip()
        if meta["guards"]!="MAILBOX_OK 18":
            raise ValueError(meta["guards"])
        for f in range(FORKS):
            plan=order(f)
            print("Fold",f,plan,flush=True)
            dest=out/str(f)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"Fold38",directory,tmp,dest,str(f),plan],
                           cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith(f"FOLD_OK {4*len(SIZES)} {12*len(SIZES)} "):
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
