"""Experiment 46. Observe the actual compressed bytes of level attachments without skipping publication."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import phase45_runs as prev
from phase45_runs import lab, t, world, fixed, base, prior, SNAP, MIXINS, ORDERS, require

EXP=lab.ROOT/"experiments/46"
GUARD=EXP/"Atomic46.java"
MOD=EXP/"Levels46.java"
HOOK=EXP/"Observe46.java"
EXTRA=["Schedule46","Output46"]
PLAN=((0,"capture"),(0,"control"),(3,"control"),(3,"capture"),(4,"capture"),(4,"control"))


def guard(out):
    # Directly call NeoForge atomicWrite. No game installation files are edited.
    paths=[]
    for name in ("neoforge-21.1.228-universal.jar","commons-io-2.15.1.jar","slf4j-api-2.0.9.jar"):
        path,=lab.LIBRARIES.rglob(name)
        paths.append(path)
    with zipfile.ZipFile(SNAP) as z:
        a=z.read("world/data/neoforge_data_attachments.dat")
    raw=gzip.decompress(a)
    require(raw[-2:]==b"s\0","version")
    b=gzip.compress(raw[:-2]+b"r\0",mtime=0)
    require(len(b)==len(a)==48,"same size")
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        work=Path(temp)
        (work/"a.gz").write_bytes(a)
        (work/"b.gz").write_bytes(b)
        cp=os.pathsep.join(map(str,[work,*paths]))
        subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--release","21","-d",work,
                        "-cp",cp,GUARD],check=True,cwd=work)
        result=subprocess.run([lab.BIN/"java","-cp",cp,"Atomic46"],cwd=work,capture_output=True,timeout=45)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        table=result.stdout.decode("ascii").replace("\r\n","\n")
        require(len(table.splitlines())==11,"case coverage")
        out.mkdir(exist_ok=False,parents=True)
        for name in ("a.gz","b.gz"):
            shutil.copyfile(work/name,out/name)
        (out/"cases.csv").write_text(table,encoding="ascii",newline="\n")
        print(table,flush=True)
        return {p.name:lab.digest(p) for p in paths}


def sources():
    return {**prev.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (GUARD,MOD,HOOK,Path(__file__))}}


def adapt(tmp,path,edits):
    code=path.read_text(encoding="utf8")
    for old,new in edits:
        require(code.count(old)==1,"unexpected driver source")
        code=code.replace(old,new)
    output=tmp/path.name
    output.write_text(code,encoding="utf8",newline="\n")
    return output


def build(tmp,observer):
    tmp.mkdir()
    driver=adapt(tmp,base.DRIVER,[
        ("verify(level,true);\n                System.out", "verify(level,true);\n                Levels46.verify(server);\n                System.out"),
        ('check(server.saveEverything(true,true,true),"warm");',
         'Levels46.prepare(server,t);\n            check(server.saveEverything(true,true,true),"warm");'),
        ("lastGame=level.getGameTime();","Levels46.prepare(server,t);\n            lastGame=level.getGameTime();"),
        ("snapshot(lastGame);","Levels46.finish();\n            snapshot(lastGame);")])
    diag=adapt(tmp,base.DIAG,[('if (p.endsWith("/entities/r.6.6.mca"))',
            '''if (p.contains("/data/neoforge_data_attachments.dat") && p.endsWith(".neoforge-tmp"))
            return p.contains("/DIM-1/")?"attach1":p.contains("/DIM1/")?"attach2":"attach0";
        if (p.endsWith("/entities/r.6.6.mca"))''')])
    _,access,cache,*rest=prior.JAVA
    src=adapt(tmp,cache,[
        ("w.data!=null && w.data.length<=4096 && w.data[4]==2","w.size>5 && w.size<=4096 && w.kind==2"),
        ("new Entry(w,raw,w.data.length,location)","new Entry(w,raw,w.size,location)")])
    mixins={"capture":MIXINS+EXTRA,"control":MIXINS,"verify":["Tick18"]}[observer]
    return world.build(tmp,[driver,diag,MOD,HOOK,access,src,*rest],mixins)


class IncompleteImage(RuntimeError):
    pass


def start(work,index,observer,verify):
    on=not verify
    trace=on and observer=="capture"
    marker="RELOADED_44 512 57" if verify else f"FINISHED_44 {4800 if on else 0} 18"
    log=lab.WORK/f"attachment46-{index}-{observer}-{marker.split()[0]}.log"
    print("Starting",index,observer,marker,flush=True)
    flags=[f"-Dchronon.verify={str(verify).lower()}",f"-Dchronon.fork={index}",
           f"-Dchronon.bare={str(not on).lower()}",f"-Dchronon.jfr={str(on).lower()}",
           f"-Dchronon.capture={str(trace).lower()}"]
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
            text.count("GUARD43_OK 2")!=int(on) or text.count("JFR43_OK")!=int(on) or
            text.count("LEVEL46_OK 726")!=int(trace) or text.count("LEVEL46_RELOADED")!=int(verify)):
        raise RuntimeError(log)


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    jars=guard(out/"guard")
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
        probe,classes=build(tmp/"measured","capture")
        baseline,old=build(tmp/"baseline","control")
        control,original=build(tmp/"verify","verify")
        require(old==original==classes,"control classes")
        meta=dict(seed=seed,sources=before,classes=classes,jars=jars,flags=lab.FLAGS,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  orders=ORDERS,plan=PLAN,checked={},aborted={})
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        for index,observer in PLAN:
            print("Observer",observer,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                work=Path(root)
                fixed.instance(work,baseline if observer=="control" else probe)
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
                for name in ["ticks.csv","images.gz","events.csv"]+(["attachments.csv"] if observer=="capture" else []):
                    shutil.copyfile(work/name,folder/name)
                for dim,prefix in enumerate(("", "DIM-1", "DIM1")):
                    src=work/"checkpoint"/prefix/"data/neoforge_data_attachments.dat"
                    shutil.copyfile(src,folder/f"level{dim}.dat")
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
