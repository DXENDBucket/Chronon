"""One production jar and a separately compiled control jar on a clean 1.21.1 dedicated server."""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import vanilla127_runs as v
from vanilla127_runs import lab,b,check,nbt,PROPS
from batch107_runs import ref

EXP=lab.ROOT/"experiments/131"
JOBS=["seed","Pwhole","Cwhole","Pcut","Ccut","Cresume","Presume","inspect"]
BASE={j:("Cresume" if j=="inspect" else j[0]+"cut" if j.endswith("resume") else "seed") for j in JOBS[1:]}


def sources():
    return v.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
        (Path(__file__),*sorted(EXP.glob("*/*.java")),EXP/"host/Inventory.java.inc")}


def build(root):
    jars=b.unpack(root)
    agent=ref.generated(root,b.EXP/"host/Agent.java",[("private static List<TickModule> modules;",
                                                         "static List<TickModule> modules;")])
    world=root/"World.java"
    raw=(b.EXP/"host/World.java").read_text(encoding="utf8")
    world.write_text(raw[:raw.index("    /** One slot")]+(EXP/"host/Inventory.java.inc").read_text(encoding="utf8")+
                     "\n}\n",encoding="utf8",newline="\n")
    host=root/"chronon.jar"
    cmd=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
    subprocess.run([*cmd,"--add-exports",b.EXPORT,"-d",root/"classes","-cp",os.pathsep.join(map(str,jars)),
                    world,agent,b.EXP/"host/TickModule.java",*sorted((EXP/"host").glob("*.java"))],check=True)
    b.jar(host,root/"classes",{"META-INF/MANIFEST.MF":b"Manifest-Version: 1.0\r\nPremain-Class: chronon.host.Agent\r\n\r\n",
                                  "names.properties":b.names()})
    mods=[]
    for folder,provider in (("mod","line.Press"),("gate","control.Traffic")):
        subprocess.run([*cmd,"--release","21","-cp",host,"-d",root/folder,
                       *sorted((EXP/folder).glob("*.java"))],check=True)
        mod=root/(folder+".jar")
        b.jar(mod,root/folder,{"META-INF/services/chronon.host.TickModule":(provider+"\n").encode("ascii")})
        mods.append(mod)
    return jars,host,mods


def server(root,built,job,source,out):
    jars,host,mods=built
    work=root/job
    (work/"mods").mkdir(parents=True)
    hook=job not in ("seed","inspect")
    if hook:
        for mod in mods:
            shutil.copyfile(mod,work/"mods"/mod.name)
    world=work/"world"
    if source:
        shutil.copytree(source,world)
        check(v.digest(source)==v.digest(world),"snapshot")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    log=lab.WORK/f"gates131-{job}.log"
    argv=["-Dpolicy="+job[0],*b.flags(jars,host,hook)]
    (work/"args.txt").write_text("\n".join('"'+x.replace("\\","/")+'"' for x in argv),encoding="utf8")
    print("Launching",job,flush=True)
    with log.open("wb") as stream, subprocess.Popen([lab.BIN/"java","@args.txt"],cwd=work,
            stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")

        def wait(marker,limit=45):
            end=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>end:
                    raise RuntimeError(f"{job} missing {marker} in {log.name}")
                time.sleep(.1)

        def send(*commands):
            print(*commands,sep="\n",file=p.stdin,flush=True)

        def sync(label,*commands):
            send(*commands,"say BARRIER_"+label)
            wait("BARRIER_"+label)

        def steps(n,total):
            send(f"tick step {n}")
            wait(f"LINE tick={total} ",12)
            sync("after_"+str(total),"data get storage chronon:line phase")

        try:
            wait("Done (",150)
            if hook:
                wait("CHRONON installed=2")
            sync("freeze","tick freeze")
            if job=="seed":
                sync("placed",*v.fixture(),"item replace block 2 4 5 container.1 with minecraft:stone 64")
                sync("flow","tick step 50")
                time.sleep(3)
                cond=" ".join(f"if items block {x} 5 {z} container.0 minecraft:cobblestone" for x,z in v.POINTS)
                send("execute "+cond+" run say ALL_FED")
                wait("ALL_FED",15)
            elif hook:
                sync("arm","chronon_arm")
                wait("LINE armed=",5)
                if not job.endswith("resume"):
                    steps(6,6)
                    sync("off","setblock 6 5 2 minecraft:air")
                    steps(1,7)
                    sync("on","setblock 6 5 2 minecraft:redstone_block")
                    steps(1,8)
                if not job.endswith("cut"):
                    steps(8,8 if job.endswith("resume") else 16)
            else:
                sync("inspect","data get storage chronon:line phase","data get block 2 4 5 Items")
            sync("saved","save-all flush")
            send("stop")
            check(p.wait(timeout=90)==0,"server exit")
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and all(s not in text for s in
        ("/ERROR]","Failed to save","Unknown or incomplete command","neoforged.","ModLauncher","Fabric Loader")),
        "log "+job)
    (out/(job+".bin")).write_bytes(nbt.region((world/"region/r.0.0.mca").read_bytes())[0])
    saved=world/"data/command_storage_chronon.dat"
    if saved.exists():
        shutil.copyfile(saved,out/(job+".dat"))
    lines=re.findall(r"(?:CHRONON |LINE |EV [BFRAX]\d |BARRIER_|ALL_FED)[^\r\n]*",text)
    (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return world


def run(out):
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"configured server only")
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        built=build(root)
        jars,host,mods=built
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],
                  stderr=subprocess.STDOUT,text=True),flags=lab.FLAGS,properties=PROPS,sources=sources(),
                  libraries=[lab.digest(p) for p in jars],bundle=lab.digest(b.BUNDLE),mappings=lab.digest(b.MAPPINGS),
                  host=lab.digest(host),modules={p.name:lab.digest(p) for p in mods},jobs=JOBS,base_world=BASE,worlds={})
        worlds={}
        for j in JOBS:
            world=worlds[j]=server(root,built,j,worlds.get(BASE.get(j)),out)
            meta["worlds"][j]=v.digest(world)
        check(meta["sources"]==sources(),"sources changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
