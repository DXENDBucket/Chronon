"""Experiment 39. Bounded online compression of committed versions before final export."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile

import fold_runs as previous
import release_runs as ref
from release_runs import lab,fixture,sync,execute,FLAGS

EXP=lab.ROOT/"experiments/39"
EXTRA=[EXP/k for k in ("Spec39.java","SpecCheck.java","Schedule39.java")]
FIELDS=previous.FIELDS
FORKS=8
GUARD="SPEC_OK running queued limit version input crc failure bytes sealed"


def order(f):
    def square(shift):
        return [(x+shift)%4 for x in (0,1,3,2)]
    def block(s,shift):
        return str(s)+"-"+"".join(map(str,square(shift)))
    return ",".join([block(0,f+1),*(block(s,f+s) for s in square(f//2+2*(f%2)))])


def sources():
    files=[*EXTRA,FIELDS,Path(__file__),Path(previous.__file__)]
    return {**previous.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp):
    original=ref.JAVA
    try:
        ref.JAVA=[*original,*previous.previous.previous.EXTRA,*previous.previous.EXTRA,*previous.EXTRA,*EXTRA]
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
        meta["guards"]=subprocess.check_output([*cmd,"SpecCheck"],
                             text=True,cwd=tmp,timeout=180).strip()
        if meta["guards"]!=GUARD:
            raise ValueError(meta["guards"])
        for f in range(FORKS):
            plan=order(f)
            print("Schedule",f,plan,flush=True)
            dest=out/str(f)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"Schedule39",directory,tmp,dest,str(f),plan],
                           cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith("SCHEDULE_OK 16 48 "):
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
