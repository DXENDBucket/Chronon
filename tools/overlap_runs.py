"""Experiment 29. Match precompression on/off and interval recording on/off at fixed reuse."""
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

EXP=lab.ROOT/"experiments/29"
PROBE=EXP/"Span29.java"
# Two complete orders, paired by adjacent JVMs differing only in precompression.
FORKS=(0,4,6,2,2,6,4,0)
MIXINS=ns.MIXINS+["FileClock","FileAccess","Offer23","Use22"]


def sources():
    files=[Path(__file__),Path(previous.__file__),PROBE]
    return {**q.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


# Generate only in the temporary build root. Keep archived source hashes intact.
# Reuse the exact nanoTime endpoints contributing to serialize and encode.
EDITS={
    "Save15.java":[
        ("bit 0: reuse","bit 0: span trace"),
        ("return REUSE && (path(fork,window)&1)!=0;","return REUSE;"),
        ("        long request,submit;","        Span29 span;\n        long request,submit;"),
        ("        current.starts[id]=System.nanoTime();",
         "        if (id==2 && Span29.recording) Span29.before();\n        current.starts[id]=System.nanoTime();"),
        ("        if (id==2) current.serialized++;",
         "        if (id==2 && Span29.recording) Span29.after(current.starts[id],end);\n        if (id==2) current.serialized++;"),
        ("            current.submitted++;",
         "            if (Span29.recording) Span29.attach(w);\n            current.submitted++;"),
        ("            Prep.init();","            Span29.init();\n            Prep.init();"),
        ("        phase=t/PERIOD;","        phase=t/PERIOD;\n        Span29.recording=(path(FORK,phase)&1)!=0;"),
        ("                    checkpoint();","                    checkpoint();\n                    Span29.dump();"),
    ],
    "Clocks.java":[
        ("Save15.leave(2);","Save15.leave(2); research.deadlines.Span29.result(ci.getReturnValue());"),
    ],
    "Prep.java":[
        ("        long queued;","        long queued;\n        Span29 span;"),
        ("                encode.addAndGet(System.nanoTime()-start);",
         "                long stop=System.nanoTime();\n                encode.addAndGet(stop-start);\n"
         "                if (span!=null) span.compressed(queued,start,stop);"),
        ("        if (!testing && !Save15.byTag.containsKey(tag)) return;",
         "        Save15.Write target=testing ? null : Save15.byTag.get(tag);\n        if (!testing && target==null) return;"),
        ("        Job job=new Job(slot,tag);",
         "        Job job=new Job(slot,tag);\n        if (target!=null) job.span=target.span;"),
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
    return [*files,PROBE]


def build(tmp):
    tmp.mkdir()
    return world.build(tmp,generate(tmp),MIXINS)


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"overlap29-{index}-{marker}.log"
    print("Starting",index,marker,"fork",f,flush=True)
    flags=[f"-Dchronon.fork={-1-f if verify else f}",f"-Dchronon.precompress={str(not verify).lower()}",
           f"-Dchronon.reuse={str(not verify).lower()}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=0 if verify else 3
    if (rc.returncode or text.count(marker+"_25")!=1 or "Failed to save" in text or
        text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [32, 0]")!=failures or
        text.count("SPANS29_FINISHED")!=int(not verify)):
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
        control,original=world.build(tmp,q.JAVA,MIXINS)
        meta=dict(seed=seed,sources=before,classes=classes,control=original,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  forks=FORKS,checked=[])
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index in range(8):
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
