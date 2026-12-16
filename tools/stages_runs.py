"""Experiment 35. Split ordinary storage writes in a balanced on/off observer trial."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import factor_runs as q
import file_runs as previous
from factor_runs import SNAP,lab,t,world,ns,fixed

# Adjacent runs invert all four phases. Every sequence with two detailed windows.
ORDERS=("1001","0110","0011","1100","0101","1010")
FORKS=tuple(range(0,2*len(ORDERS),2))
MIXINS=previous.MIXINS+["Deflate35","Writes35"]
EXP=lab.ROOT/"experiments/35"
EXTRA=[EXP/"Probe35.java",EXP/"Stages35.java"]


def sources():
    files=[Path(__file__),Path(previous.__file__),*EXTRA]
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


# Keep the original failure tests and preflight, then use the serial path in all windows.
EDITS={
    "Save15.java":[
        ("return REUSE && (path(fork,window)&1)!=0;","return false;"),
        ("Prep.reset(EXPERIMENT ? path(FORK,phase)&2 : 0);","Prep.reset(0);"),
        ("        long request,submit;","        Probe35.Span span;\n        long request,submit;"),
        ("            current.submitted++;","            Probe35.attach(w);\n            current.submitted++;"),
        ("            Prep.init();","            Probe35.init();\n            Prep.init();"),
        ("                    checkpoint();","                    checkpoint();\n                    Probe35.dump();"),
        ("            w.fileStart=System.nanoTime()-origin;",
         "            Probe35.mark(4);\n            w.fileStart=System.nanoTime()-origin;"),
        ("        } else w.fileStop=System.nanoTime()-origin;",
         "        } else {\n            w.fileStop=System.nanoTime()-origin;\n            Probe35.mark(5);\n        }"),
    ],
    "Hooks.java":[
        ("        return Prep.stream((RegionFileStorage)(Object)this,file,pos,tag);",
         "        research.deadlines.Probe35.mark(0);\n"
         "        var out=Prep.stream((RegionFileStorage)(Object)this,file,pos,tag);\n"
         "        research.deadlines.Probe35.mark(1);\n        return out;"),
        ("        if (!(output instanceof Prep.Prepared)) NbtIo.write(tag,output);",
         "        research.deadlines.Probe35.mark(2);\n"
         "        if (!(output instanceof Prep.Prepared)) NbtIo.write(tag,output);\n"
         "        research.deadlines.Probe35.mark(3);"),
    ]
}


def generate(tmp):
    files=[]
    for p in q.JAVA:
        if p.name in EDITS:
            text=p.read_text(encoding="utf8")
            for old,new in EDITS[p.name]:
                if text.count(old)!=1:
                    raise ValueError((p,old))
                text=text.replace(old,new)
            p=tmp/p.name
            p.write_text(text,encoding="utf8",newline="\n")
        files.append(p)
    if {p.name for p in files if p.parent==tmp}!=set(EDITS):
        raise ValueError("incomplete instrumentation")
    return [*files,*EXTRA]


def build(tmp):
    tmp.mkdir()
    return world.build(tmp,generate(tmp),MIXINS)


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"stages35-{index}-{marker}.log"
    print("Starting",index,marker,"order",ORDERS[index],flush=True)
    flags=[f"-Dchronon.measure={ORDERS[index]}",f"-Dchronon.fork={-1-f if verify else f}",f"-Dchronon.precompress={str(not verify).lower()}",
           f"-Dchronon.reuse={str(not verify).lower()}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=0 if verify else 3
    if (rc.returncode or text.count(marker+"_25")!=1 or "Failed to save" in text or
        text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [32, 0]")!=failures or
        text.count("PROBE35_OK 960")!=int(not verify)):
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
        probe,classes=build(tmp/"measured")
        control,original=world.build(tmp,q.JAVA,previous.MIXINS)
        meta=dict(seed=seed,sources=before,classes=classes,control=original,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  forks=FORKS,orders=ORDERS,checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index in range(len(ORDERS)):
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,probe)
                shutil.copytree(snap/"world",work/"world")
                start(work,index,False)
                folder=out/str(index)
                folder.mkdir()
                for p in work.glob("*.csv"):
                    shutil.copyfile(p,folder/p.name)
                shutil.copyfile(work/"contracts.txt",folder/"contracts.txt")
                previous.check_inputs(out,index)
                verify=work/"verify"
                fixed.instance(verify,control)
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
