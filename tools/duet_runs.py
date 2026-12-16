"""Measure paired foreground and background writes on private copies, experiment 33."""
import argparse
import json
import os
from pathlib import Path
import platform
import tempfile

import region_fixture as fixture
import sync_runs as sync
from sync_runs import lab,execute,FLAGS,FORKS

EXP=fixture.EXP
JAVA=[*sync.JAVA,EXP/"Duet33.java"]


def order(fork):
    # Independent warm-up permutation, then a balanced 4 x 4 square of windows.
    return sync.plan(16+fork,1)[:4]+sync.plan(16+fork,0)[:16]


def sources():
    paths=[Path(__file__),Path(fixture.__file__),Path(__file__).with_name("region_capture.py"),
           JAVA[-1],fixture.PATCH,fixture.META,fixture.WRITES]
    return {**sync.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in paths}}


def run(out):
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,seed=sync.SEED,
              input=sync.fixture(),java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              logical=os.cpu_count(),platform=platform.platform(),python=platform.python_version(),runs=[])
    if 'version "21.' not in meta["java"].splitlines()[0]:
        raise ValueError("set JDK21")
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        meta["region"]=fixture.prepare(tmp=tmp)
        classes=tmp/"classes"
        classes.mkdir()
        execute(lab.BIN/"javac","--release","21","-encoding","UTF-8","-d",classes,*JAVA)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"-cp",classes]
        meta["guards"]=execute(*cmd,"FrameCheck",sync.FIXTURE)
        if not meta["guards"].startswith("FRAME_OK "):
            raise ValueError("frame checks")
        print(meta["guards"],flush=True)
        out.mkdir(parents=True,exist_ok=False)
        for fork in range(FORKS):
            plan=order(fork)
            print("Duet",fork,plan,flush=True)
            dest=out/str(fork)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=execute(*cmd,"Duet33",directory,tmp,dest,str(fork),plan,sync.FIXTURE)
                if any(Path(directory).iterdir()) or not check.startswith("DUET_OK 20 "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=fork,order=plan,check=check))
        if meta["sources"]!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
