"""Reduce the long final flush to repeated saves without barrel edits. Separate JFR run."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import cadence_runs as host
from cadence_runs import lab,t,world,fixed,ns,SNAP
from factor_report import require

JAVA=[host.EXP/"quiet/Save15.java",world.EXP/"Barrels.java",ns.EXP/"Tick18.java"]


def sources():
    files=[Path(__file__),*JAVA]
    return {**host.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}}


def build(tmp):
    tmp.mkdir()
    return world.build(tmp,JAVA,["Tick18"])


def run(out):
    java=t.runtime()
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as directory:
        tmp=Path(directory)
        probe,classes=build(tmp/"build")
        work=tmp/"instance"
        fixed.instance(work,probe)
        with zipfile.ZipFile(SNAP) as archive:
            archive.extractall(work)
        seed=json.loads((work/"seed.json").read_text())
        require(seed["java"]==java and seed["properties"]==t.PROPS and
                seed["world"]==lab.manifest(work/"world"),"world drift")
        log=lab.WORK/"quiet40.log"
        with log.open("wb") as stream:
            rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,"@"+lab.ARGS.as_posix(),"nogui"],cwd=work,stdout=stream,
                              stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
        text=log.read_text(encoding="utf8",errors="replace")
        if rc.returncode or text.count("QUIET_40 512")!=1 or "Failed to save" in text or "Failed to store chunk" in text:
            raise RuntimeError(log)
        require(before==sources(),"diagnostic source changed")
        out.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(work/"quiet.csv",out/"quiet.csv")
        meta=dict(sources=before,java=java,classes=classes,flags=lab.FLAGS,files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


def barriers(folder):
    meta=json.loads((folder/"manifest.json").read_text())
    with zipfile.ZipFile(SNAP) as archive:
        seed=json.loads(archive.read("seed.json"))
    require(meta["sources"]==sources() and meta["flags"]==lab.FLAGS and meta["java"]==seed["java"] and
            meta["files"]=={"quiet.csv":lab.digest(folder/"quiet.csv")},"diagnostic provenance")
    with (folder/"quiet.csv").open() as stream:
        rows=list(csv.DictReader(stream))
    events=[]
    calls=[]
    for r in rows:
        a=int(r["start"])
        b=a+int(r["duration"])
        require(b>=a,"negative duration")
        if r["event"]=="chronon.Barrier":
            calls.append((int(r["tick"]),a,b,int(r["dirty"])))
        else:
            require(r["event"] in ("jdk.FileForce","jdk.FileWrite","jdk.GCPhasePause"),"unknown event")
            events.append((r["event"],a,b,r["target"]))
    calls.sort()
    require([c[0] for c in calls]==[40,*range(80,104)] and
            all(l[2]<=r[1] for l,r in zip(calls,calls[1:])),"barrier coverage")
    for tick,a,b,dirty in calls:
        spans=[(name,min(y,b)-max(x,a),target) for name,x,y,target in events if x<b and y>a]
        def times(name):
            return [n for k,n,_ in spans if k=="jdk."+name]
        forces=times("FileForce")
        writes=times("FileWrite")
        yield dict(tick=tick,dirty=dirty,wall_ns=b-a,forces=len(forces),max_force_ns=max(forces,default=0),
                   writes=len(writes),fixture_writes=sum(k=="jdk.FileWrite" and target=="fixture" for k,_,target in spans),
                   max_write_ns=max(writes,default=0),max_pause_ns=max(times("GCPhasePause"),default=0))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    lab.WORK.mkdir(exist_ok=True)
    run(parser.parse_args().results)
