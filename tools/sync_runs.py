"""Experiment 32: fixed-byte and GZIP trials on private synchronous temporary files."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import zipfile

import lab

EXP=lab.ROOT/"experiments/32"
FIXTURE=lab.ROOT/"experiments/19/snapshot.zip"
JAVA=[EXP/"Sync32.java",EXP/"FrameCheck.java"]
FLAGS=["-Xms512m","-Xmx1536m","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]
FORKS=8
SEED="chronon-32-sync-01"
BASE=("0132","1203","2310","3021")


def plan(fork,phase):
    # Re-label then permute rows using stable keyed hashes. In every aligned
    # block of 16 trials each ordered non-self transition occurs once inside
    # a quartet. Transitions across quartet boundaries are not constrained.
    order=[]
    for block in range(16):
        def permutation(label):
            return sorted(range(4),key=lambda i:hashlib.sha256(
                f"{SEED}/{fork}/{phase}/{block}/{label}/{i}".encode()).digest())
        modes=permutation("modes")
        for i in permutation("rows"):
            order.extend(str(modes[int(k)]) for k in BASE[i])
    return "".join(order)


def sources():
    files=[FIXTURE,*JAVA,Path(__file__),Path(lab.__file__)]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def fixture():
    with zipfile.ZipFile(FIXTURE) as z:
        file=z.read("world/level.dat")
        seed=json.loads(z.read("seed.json"))
    raw=gzip.decompress(file)
    sha=hashlib.sha256(file).hexdigest()
    if sha!=seed["world"]["level.dat"] or file[:10].hex()!="1f8b08000000000000ff":
        raise ValueError("snapshot mismatch")
    return dict(packed=len(file),raw=len(raw),sha256=sha,raw_sha256=hashlib.sha256(raw).hexdigest())


def execute(*cmd):
    return subprocess.check_output(cmd,text=True,stderr=subprocess.STDOUT,timeout=180).strip()


def run(out):
    java=lab.BIN/"java"
    version=execute(java,"-version")
    if not version.splitlines()[0].split('"')[1].startswith("21."):
        raise ValueError("set JDK21 to a JDK 21 installation")
    data=fixture()
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,seed=SEED,
              input=data,java=version,javac=execute(lab.BIN/"javac","-version"),
              logical=os.cpu_count(),platform=platform.platform(),python=platform.python_version(),runs=[])
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        classes=Path(tmp)/"classes"
        classes.mkdir()
        execute(lab.BIN/"javac","--release","21","-encoding","UTF-8","-d",classes,*JAVA)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"-cp",classes]
        meta["guards"]=execute(*cmd,"FrameCheck",FIXTURE)
        print(meta["guards"],flush=True)
        if not meta["guards"].startswith("FRAME_OK "):
            raise ValueError("failure checks")
        out.mkdir(parents=True,exist_ok=False)
        for fork in range(FORKS):
            orders=[plan(fork,p) for p in (0,1)]
            print("Starting",fork,"paced first" if fork%2 else "burst first",flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                check=execute(*cmd,"Sync32",FIXTURE,root,str(fork),*orders,out/f"{fork}.csv")
                if any(Path(root).iterdir()) or not check.startswith(f"SYNC32_OK 640 {data['packed']} {data['raw']} "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=fork,orders=orders,check=check))
        if meta["sources"]!=sources():
            raise ValueError("sources changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
