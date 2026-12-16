"""Experiment 30. Vary worker count at constant palette reuse and span recording."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import overlap_runs as spans
import factor_runs as q
import file_runs as previous
from factor_runs import SNAP,lab,t,world,ns,fixed

# Each half covers all modes at each phase. The second reverses the first.
ORDERS=("0120","1201","2012","2102","1021","0210")
FORKS=tuple(range(0,2*len(ORDERS),2))  # Always select layout zero.
MIXINS=spans.MIXINS


def sources():
    files=[Path(__file__),Path(spans.__file__)]
    return {**spans.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def generate(tmp):
    files=spans.generate(tmp)
    # Modify only temporary sources. Select the pool before the timed window.
    save=tmp/"Save15.java"
    code=save.read_text(encoding="utf8")
    begin=code.index("    // bit 0: span trace")
    end=code.index("    static boolean reuse",begin)
    for old,new in [
        (code[begin:end], '    static final String ORDER=System.getProperty("chronon.order");\n\n'),
        ("Span29.recording=(path(FORK,phase)&1)!=0;","Span29.recording=true;"),
        ("Prep.reset(EXPERIMENT ? path(FORK,phase)&2 : 0);",
         "Prep.reset(EXPERIMENT ? ORDER.charAt(phase)-'0' : 0);"),
    ]:
        if code.count(old)!=1:
            raise ValueError(old)
        code=code.replace(old,new)
    save.write_text(code,encoding="utf8",newline="\n")
    trace=spans.PROBE.read_text(encoding="utf8")
    if files[-1]!=spans.PROBE or trace.count("2*Save15.COUNT")!=1:
        raise ValueError("unexpected trace template")
    trace=trace.replace("Two recorded","All four recorded").replace("2*Save15.COUNT","Save15.WINDOWS*Save15.COUNT")
    files[-1]=tmp/spans.PROBE.name
    files[-1].write_text(trace,encoding="utf8",newline="\n")
    return files


def build(tmp):
    tmp.mkdir()
    return world.build(tmp,generate(tmp),MIXINS)


def start(work,index,verify):
    f=FORKS[index]
    marker="CHECKED" if verify else "FINISHED"
    log=lab.WORK/f"lanes30-{index}-{marker}.log"
    print("Starting",index,marker,"order",ORDERS[index],flush=True)
    flags=[f"-Dchronon.order={ORDERS[index]}",f"-Dchronon.fork={-1-f if verify else f}",f"-Dchronon.precompress={str(not verify).lower()}",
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
