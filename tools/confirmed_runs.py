"""Experiment 42. Ordered entity storage replay on the local 1.21.1 RegionFile."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import zipfile

import release_runs as ref
from release_runs import lab,FLAGS,execute
import entities_report as host
import entity_nbt as nbt

EXP=lab.ROOT/"experiments/42"
RAW=host.host.EXP/"runs"
JAVA=[EXP/k for k in ("Store42.java","Channel42.java","Replay42.java","Guard42.java")]
TRACES=(0,3,4)
FORKS=12
GUARDS="GUARDS_OK 18720 21 3"


def order(f):
    # Warm all four arms, then rotate scenario and path orders independently.
    def row(m,shift):
        return [m*4+(k+shift)%4 for k in (0,1,3,2)]
    modes=[(f+k)%6 for k in (0,1,5,2,4,3)]
    return row((f+3)%6,f+1)+[w for m in modes for w in row(m,m+f)]


def sources():
    files=[*JAVA,Path(__file__),Path(ref.__file__),Path(host.__file__),Path(nbt.__file__),
           Path(host.host.__file__),RAW/"manifest.json",host.host.SNAP,lab.ROOT/"tools/lab.py"]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def inputs(tmp=None):
    host.provenance(RAW)
    with zipfile.ZipFile(host.host.SNAP) as z:
        seed=z.read("world/entities/r.6.6.mca")
    keys=list(nbt.region(seed))
    def store(name,data):
        if tmp is not None:
            (tmp/name).write_bytes(data)
        return hashlib.sha256(data).hexdigest()
    hashes={"before":store("before",seed)}
    for f in TRACES:
        base=RAW/str(f)
        times=host.clock(f,host.read(base/"ticks.csv"))
        groups=[bytearray() for _ in range(6)]
        with gzip.open(base/"records.gz") as stream:
            for w in host.read(base/"writes.csv"):
                t=times[w["tick"]]
                host.audit_write(t,w)
                raw=nbt.take(stream,nbt.number(stream))
                frame=nbt.take(stream,w["size"])
                nbt.take(stream,8192)
                if nbt.decode(frame)!=raw:
                    raise ValueError("input mismatch")
                groups[t["mode"]].extend(struct.pack(">II",keys[w["slot"]],len(raw))+raw+
                                         struct.pack(">I",len(frame))+frame)
            if stream.read(1):
                raise ValueError("extra records")
        name="input"+str(f)
        hashes[name]=store(name,b"".join(groups))
    return hashes


def build(tmp):
    old=ref.JAVA
    try:
        ref.JAVA=JAVA
        return ref.compile_probe(tmp)
    finally:
        ref.JAVA=old


def run(out):
    java=lab.BIN/"java"
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,
              java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              platform=platform.platform(),logical=os.cpu_count(),python=platform.python_version(),runs=[])
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        args,classes,meta["libraries"]=build(tmp)
        meta["input"]=inputs(tmp)
        meta["classes"]=lab.manifest(classes)
        prior=json.loads((lab.ROOT/"experiments/36/runs/manifest.json").read_text())
        for k in ("flags","libraries","java","javac"):
            if prior[k]!=meta[k]:
                raise ValueError(k)
        cmd=[java,*FLAGS,"@"+str(args)]
        print("Checking ordered writes and failures",flush=True)
        meta["guards"]=subprocess.check_output([*cmd,"Guard42",tmp],cwd=tmp,text=True,timeout=240).strip()
        if meta["guards"]!=GUARDS:
            raise ValueError(meta["guards"])
        out.mkdir(parents=True,exist_ok=False)
        for f in range(FORKS):
            trace=TRACES[f%3]
            plan=order(f)
            dest=out/str(f)
            dest.mkdir()
            print("Replay",f,"trace",trace,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                result=subprocess.check_output([*cmd,"Replay42",tmp,directory,dest,str(trace),
                         ",".join(map(str,plan))],cwd=tmp,text=True,timeout=180).strip()
                if result!="REPLAY_OK 28 7280" or any(Path(directory).iterdir()):
                    raise ValueError(result)
            meta["runs"].append(dict(fork=f,trace=trace,order=plan,result=result))
        if meta["sources"]!=sources():
            raise ValueError("source drift")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    run(p.parse_args().out.resolve())
