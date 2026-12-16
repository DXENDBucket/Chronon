"""Experiment 45. Pair the original JFR observer with timed, anonymous save phases."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import observer44_runs as base
import host43_runs as prior
from host43_runs import ORDERS,SNAP,lab,t,world,fixed,MIXINS
from deadline_report import require

EXP=lab.ROOT/"experiments/45"
DIAG=EXP/"Diagnostic43.java"
PHASE=EXP/"Phases.java"
EXTRA=["Save45","Level45","Map45","Entity45","Storage45","Tag45","Worker45"]
# The complementary Latin rotations to the light controls of 44, including fork 2.
PLAN=((2,"phase"),(2,"jfr"),(5,"jfr"),(5,"phase"),(1,"phase"),(1,"jfr"))


def sources():
    return {**base.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (DIAG,PHASE,Path(__file__))}}


def build(tmp):
    tmp.mkdir()
    # Keep the pinned candidate, invalidation hooks and contract tests from 43.
    # Only read the byte count and compression kind from the channel call.
    _,access,cache,*rest=prior.JAVA
    text=cache.read_text(encoding="utf8")
    edits=[("w.data!=null && w.data.length<=4096 && w.data[4]==2","w.size>5 && w.size<=4096 && w.kind==2"),
           ("new Entry(w,raw,w.data.length,location)","new Entry(w,raw,w.size,location)")]
    for old,new in edits:
        require(text.count(old)==1,"candidate drift")
        text=text.replace(old,new)
    require("w.data" not in text,"retained copy")
    src=tmp/cache.name
    src.write_text(text,encoding="utf8",newline="\n")
    return world.build(tmp,[base.DRIVER,DIAG,PHASE,access,src,*rest],MIXINS+EXTRA)


class IncompleteImage(RuntimeError):
    pass


def start(work,index,observer,verify):
    on=not verify
    jfr=not verify
    marker="RELOADED_44 512 57" if verify else f"FINISHED_44 {4800 if on else 0} 18"
    log=lab.WORK/f"phase45-{index}-{observer}-{marker.split()[0]}.log"
    print("Starting",index,observer,marker,flush=True)
    flags=[f"-Dchronon.verify={str(verify).lower()}",f"-Dchronon.fork={index}",
           f"-Dchronon.bare={str(not on).lower()}",f"-Dchronon.jfr={str(jfr).lower()}"]
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    failures=2*on
    if on and "java.lang.AssertionError: pending at image" in text:
        n=text.split("java.lang.AssertionError: pending at image")[0].count("All dimensions are saved")
        raise IncompleteImage(n)
    if (rc.returncode or text.count(marker)!=1 or "Failed to save" in text or "Could not save data" in text or
            text.count("Failed to store chunk")!=failures or text.count("Failed to store chunk [0, 0]")!=failures or
            text.count("GUARD43_OK 2")!=int(on) or text.count("JFR43_OK")!=int(jfr)):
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
        baseline,old=base.build(tmp/"baseline",True)
        control,original=base.build(tmp/"control",False)
        require(old==original,"control classes")
        meta=dict(seed=seed,sources=before,classes=classes,control=original,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  orders=ORDERS,plan=PLAN,checked={},aborted={})
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        out.mkdir(parents=True,exist_ok=False)
        for index,observer in PLAN:
            print("Observer",observer,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,baseline if observer=="jfr" else probe)
                shutil.copytree(snap/"world",work/"world")
                key=f"{observer}-{index}"
                try:
                    start(work,index,observer,False)
                except IncompleteImage as exc:
                    # No late image or extra drain. Record the abort and start a fresh world.
                    meta["aborted"][key]=dict(reason="pending at image",flush_markers=exc.args[0])
                    print("Incomplete window",key,flush=True)
                    continue
                folder=out/key
                folder.mkdir()
                for name in ["ticks.csv","images.gz","events.csv"]+(["detail.csv","system.csv"] if observer=="phase" else []):
                    shutil.copyfile(work/name,folder/name)
                verify=work/"verify"
                fixed.instance(verify,control)
                shutil.copytree(work/"checkpoint",verify/"world")
                shutil.copyfile(work/"time.txt",verify/"time.txt")
                start(verify,index,observer,True)
                meta["checked"][key]=(work/"time.txt").read_text()
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")
        require(not meta["aborted"],"incomplete runs recorded, no complete comparison")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("results",type=Path)
    lab.WORK.mkdir(exist_ok=True)
    run(p.parse_args().results)
