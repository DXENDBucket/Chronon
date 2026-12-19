"""Measure server chunk work on 214's paid snapshot with unmodified game clients."""
from argparse import ArgumentParser
from contextlib import ExitStack
import gzip
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch

import loop214_runs as prev
from loop214_runs import lab,check,modified,b,g,q,online,phase

EXP=lab.ROOT/"experiments/219"
COVER=EXP/"Cover.java"
# B empty, N near, M overlap, H partial overlap, F separated, T movement.
# S/E sprint empty/online, O real queries, V/D change view/simulation only, U no inner probes.
JOBS="0S 0E 0B 0N 0M 0H 0F 0T 0V 0D 0O 0U 1F 1M 1N 2N 2M 2F".split()
SECOND={"M":10,"H":106,"F":522,"T":10}
MOVES=(42,106,522,106,10)
ATTACH=online.attach
INSTRUMENT=prev.instrument
SOURCES=prev.sources
SAMPLE=prev.sample


def sources():
    return SOURCES()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (COVER,Path(__file__))}


def instrument(paths,root):
    return [*modified(INSTRUMENT(paths,root),root,{
        "Agent.java":[("Loop.premain(jvm);","Loop.premain(jvm);\n        Cover.premain(jvm);")],
        "Loop.java":[("        if(index>0) {","        Cover.step(index);\n        if(index>0) {")]}),COVER]


def seed(root,out,port,reference,build=instrument):
    if not reference:
        with patch.object(prev,"instrument",build):
            return prev.seed_world(root,out,port)
    # Use the actual 214 snapshot when present. Never boot it in place.
    ref=prev.EXP/"runs"
    old=json.loads((ref/"manifest.json").read_text(encoding="utf8"))
    check(lab.manifest(reference/"world")==old["snapshot"],"not the 214 world")
    for file in ref.glob("seedGI*"):
        check(lab.digest(file)==old["files"][file.name],"old record")
        shutil.copyfile(file,out/file.name)
    where=root/"seed"
    with patch.dict(os.environ,JDK_JAVA_OPTIONS="--add-exports="+q.build.base.EXPORT):
        server=q.build.install(where,extra=build)
    shutil.copyfile(prev.SITES,where/"sites214.txt")
    vc,sdk=phase.native(root)
    shutil.copyfile(root/"counter.dll",where/"counter.dll")
    server.update({"sites214.txt":lab.digest(prev.SITES),"counter.dll":lab.digest(root/"counter.dll"),
                   "compiler":vc,"sdk":sdk})
    shutil.copytree(reference/"world",where/"world")
    (where/"prepared").write_text("Chronon live 1.21.1\n",encoding="ascii")
    return dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                os=platform.platform(),cpu=platform.processor(),server=server,flags=lab.FLAGS,reference=214,
                snapshot=old["snapshot"],clients={},port=port,files=lab.manifest(out))


def distances(a):
    return (10 if a=="V" else 6,10 if a=="D" else 6)


def attach(stack,s,args,arm,a):
    people=ATTACH(stack,s,args,"B" if a in "BS" else "M" if a in SECOND else "N")
    if a in "HF":
        s.sync(f"tp ChrononTwo {SECOND[a]}.5 -60 3.5 0 39")
        time.sleep(6)
    return people


def record(home,out,j,filename):
    data=(home/(filename+".csv")).read_bytes()
    (out/(j+"-"+filename+".csv.gz")).write_bytes(gzip.compress(data,mtime=0))


def sample(home,out,j,port,args,*,extra=(),scene=None):
    a=scene or j[-1]
    capture=a!="U"
    view,sim=distances(a)
    configure=g.qa.runtime
    wait=b.Server.wait
    def runtime(folder):
        live=configure(folder)
        props=live.properties
        def set_distances(target,p):
            props(target,p)
            f=target/"server.properties"
            raw=f.read_text(encoding="ascii")
            for key,n in (("view",view),("simulation",sim)):
                check(raw.count(key+"-distance=6\n")==1,"distance")
                raw=raw.replace(key+"-distance=6\n",f"{key}-distance={n}\n")
            f.write_text(raw,encoding="ascii",newline="\n")
        live.properties=set_distances
        return live

    class Trial(b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dcover219="+str(capture).lower(),"-Dmove219="+str(a=="T").lower(),*extra)

        def wait(self,key,*params,**kwargs):
            if a=="T" and key=="LIVE measured 768":
                for gate,x in enumerate(MOVES,1):
                    wait(self,"MOVE gate "+str(128*gate),timeout=60)
                    self.sync(f"tp ChrononTwo {x}.5 -60 3.5 0 39")
            return wait(self,key,*params,**kwargs)

    # Retain 214's real query, stop, stock, loop, network and log collection.
    with patch.object(b,"Server",Trial),patch.object(g.qa,"runtime",runtime),patch.object(
            online,"attach",lambda *params:attach(*params,a=a)):
        key=j[:-1]+("S" if a=="E" else a)
        # Use a private staging directory so sprint-online cannot overwrite sprint-empty.
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            info=SAMPLE(home,Path(tmp),key,port,args)
            for file in Path(tmp).iterdir():
                shutil.copyfile(file,out/(j+file.name[len(key):]))
    if capture:
        record(home,out,j,"cover")
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    sites=re.findall(r"(?:COVER site |MOVE gate )[^\r\n]+",log)
    (out/(j+"-sites.txt")).write_text("".join(s+"\n" for s in sites),encoding="ascii",newline="\n")
    return info


def collect(a,schedule=JOBS,inputs=sources,build=instrument,measure=sample,verify=None):
    root,out=a.cache.resolve(),a.output.resolve()
    state=root/"state.json"
    if not state.exists():
        check(not out.exists() and not root.exists(),"new paths required")
        root.mkdir(parents=True)
        out.mkdir(parents=True)
        info=seed(root,out,a.port,a.reference,build)
        info.update(sources=inputs(),jobs=schedule)
        state.write_text(json.dumps(info,indent=2),encoding="utf8")
    info=json.loads(state.read_text(encoding="utf8"))
    check(info["sources"]==inputs() and info["jobs"]==schedule and info["port"]==a.port,"changed inputs")
    check(all(lab.digest(out/k)==v for k,v in info["files"].items()),"old samples")
    import traffic213_report as audit
    audit.seed(out)
    for j in a.jobs:
        check(j in schedule,"job")
        if j in info["clients"]: continue
        print("Starting",j,time.strftime("%H:%M:%S"),flush=True)
        with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as tmp:
            home=Path(tmp)/"real"
            shutil.copytree(root/"seed",home)
            check(lab.manifest(home/"world")==info["snapshot"],"snapshot")
            for k,v in info["server"].items():
                if k not in ("compiler","sdk"): check(lab.digest(home/k)==v,"install "+k)
            try:
                info["clients"][j]=measure(home,out,j,a.port,(a.minecraft,a.client,a.version))
            except BaseException:
                if (home/"trial.log").exists(): shutil.copyfile(home/"trial.log",root/(j+"-failed.log"))
                raise
        if verify: verify(out,j)
        info["files"]=lab.manifest(out)
        state.with_suffix(".tmp").write_text(json.dumps(info,indent=2),encoding="utf8")
        state.with_suffix(".tmp").replace(state)
    if len(info["clients"])==len(schedule):
        check(info["sources"]==inputs(),"sources")
        (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8",newline="\n")


def args(schedule=JOBS):
    p=ArgumentParser(description=__doc__)
    for key in ("output","cache","minecraft","client","version"):
        p.add_argument(key,type=Path)
    p.add_argument("--port",type=int,default=25619)
    p.add_argument("--reference",type=Path,help="optional cached 214 seed folder")
    p.add_argument("--jobs",nargs="+",default=schedule)
    return p.parse_args()


if __name__=="__main__":
    collect(args())
