"""Experiment 34. Paired arrival and compression controls at fixed save cadence."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile

import duet_runs as base
from duet_runs import lab,sync,fixture,execute,FLAGS,FORKS

EXP=lab.ROOT/"experiments/34"
JAVA=[*base.JAVA,EXP/"Release34.java"]
HOST=lab.ROOT/"experiments/26/runs"
TRACE=HOST/"3"
INPUTS=[TRACE/s for s in ("writes0.csv","ticks0.csv","stages.csv")]
SEED="chronon34"
PERIOD=50_000_000


def order(fork):
    def rank(k):
        return hashlib.sha256(f"{SEED}:{k}".encode()).digest()
    row=sorted(range(8),key=rank)[fork]
    first=[(x+row)%8 for x in (0,1,7,2,6,3,5,4)]
    return "".join(map(str,first[::-1]+first+[x^1 for x in first]))


def sources():
    paths=[Path(__file__),JAVA[-1],Path(base.__file__),HOST/"manifest.json",*INPUTS]
    return {**base.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in paths}}


def clock():
    meta=json.loads((HOST/"manifest.json").read_text())
    if meta["forks"][3]!=0 or not meta["trace"][3]:
        raise ValueError("expected unaccelerated traced submitter")
    records=[]
    for p in INPUTS:
        if lab.digest(p)!=meta["files"]["3/"+p.name]:
            raise ValueError("changed host records")
        with p.open() as src:
            records.append(list(csv.DictReader(src)))
    writes,ticks,stages=records
    ref,_=fixture.trace()
    if len(writes)!=480 or len(ticks)!=72 or len(stages)!=48:
        raise ValueError("incomplete host window")
    result=[]
    for i in range(12):
        t,s=ticks[i],stages[i]
        start=int(t["begin"])
        level=int(s["create_start"])-start
        requests=[]
        if not (int(s["tick"])==int(t["tick"])==260+i and t["row"]==str(i)):
            raise ValueError("wrong batch")
        for j in range(i*40,i*40+40):
            row=writes[j]
            if any(row[k]!=ref[j][k] for k in ("x","z","row","zlib","full","palettes")):
                raise ValueError("payload mismatch")
            requests.append(int(row["request"])-start)
        if not (0<requests[0]<=requests[-1]<level<PERIOD and sorted(requests)==requests):
            raise ValueError("release order")
        result.append((level,requests))
    return result


def schedule():
    return b"".join(struct.pack(">41q",level,*r) for level,r in clock())


def classpath():
    paths=[lab.LIB/lab.NF.relative_to("libraries")/"neoforge-21.1.228-server.jar"]
    paths.extend(p for p in sorted(lab.LIB.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    if not paths[0].is_file():
        raise FileNotFoundError("expected local NeoForge 21.1.228 server libraries in .local/libraries")
    return list(dict.fromkeys(paths))


def compile_probe(tmp):
    classes=tmp/"classes"
    classes.mkdir()
    libs=classpath()
    args=tmp/"cp.args"
    args.write_text('-cp\n"'+os.pathsep.join(p.as_posix() for p in (classes,*libs))+'"\n',encoding="utf8")
    subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8","-d",classes,"@"+str(args),*JAVA],check=True,timeout=180)
    return args,classes,{p.relative_to(lab.LIB).as_posix():lab.digest(p) for p in libs}


def run(out,pilot=False):
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    times=schedule()
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,seed=SEED,
              input=sync.fixture(),java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              logical=os.cpu_count(),platform=platform.platform(),python=platform.python_version(),
              times=fixture.sha(times),runs=[])
    if 'version "21.' not in meta["java"].splitlines()[0]:
        raise ValueError("set JDK21")
    if os.name=="nt":
        meta["hardware"]=execute("powershell.exe","-NoProfile","-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
            "[Environment]::OSVersion.Version.ToString()").splitlines()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        meta["region"]=fixture.prepare(tmp=tmp)
        (tmp/"times").write_bytes(times)
        args,classes,meta["libraries"]=compile_probe(tmp)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"@"+str(args)]
        meta["guards"]=execute(*cmd,"FrameCheck",sync.FIXTURE)
        if not meta["guards"].startswith("FRAME_OK "):
            raise ValueError("frame checks")
        print(meta["guards"],flush=True)
        out.mkdir(parents=True,exist_ok=False)
        for fork in range(1 if pilot else FORKS):
            plan=order(fork)[:8 if pilot else 24]
            print("Release",fork,plan,flush=True)
            dest=out/str(fork)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"Release34",directory,tmp,dest,str(fork),plan,sync.FIXTURE],
                           cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith(f"RELEASE_OK {len(plan)} "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=fork,order=plan,check=check))
        if meta["sources"]!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--pilot",action="store_true")
    args=parser.parse_args()
    run(args.output.resolve(),args.pilot)
