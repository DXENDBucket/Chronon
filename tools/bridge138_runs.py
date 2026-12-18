"""Boot one pair of byte-identical service providers on two hosts. Exchange their live checkpoints."""
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import matrix136_runs as native
from matrix136_runs import lab,d,b,check

EXP=lab.ROOT/"experiments/138"
JOBS=["seed","CNwhole","CNcut","CVresume","CVcut","CNresume","inspect"]
BASE={"CNwhole":"seed","CNcut":"seed","CVresume":"CNcut","CVcut":"seed","CNresume":"CVcut","inspect":"CNresume"}
NEO={"CNwhole","CNcut","CNresume"}
TOML=b"""modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="chronon_lab"
version="0.1.0"
displayName="Chronon host comparison"
"""


def sources():
    return native.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
        (Path(__file__),EXP/"Bridge.java",EXP/"World.java")}


def bridge(root):
    cp=[lab.WORK/lab.NF/"neoforge-21.1.228-server.jar"]
    cp.extend(p for p in sorted(lab.LIB.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    files=[EXP/"Bridge.java",EXP/"World.java",b.EXP/"host/TickModule.java",d.EXP/"host/Gate.java",d.EXP/"host/Ports.java"]
    subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8",
                    "-cp",os.pathsep.join(map(str,cp)),"-d",root/"bridge",*files],check=True)
    dest=root/"chronon-lab.jar"
    b.jar(dest,root/"bridge",{"META-INF/neoforge.mods.toml":TOML})
    return dest


def neo(root,built,jar,j,source,out):
    print("Launching",j,"NeoForge",flush=True)
    work=root/j
    (work/"mods").mkdir(parents=True)
    (work/"native").mkdir()
    for mod in built[2]:
        dst=work/"native"/mod.name
        shutil.copyfile(mod,dst)
        check(lab.digest(mod)==lab.digest(dst),"provider")
    shutil.copyfile(jar,work/"mods"/jar.name)
    shutil.copytree(lab.LIB,work/"libraries")
    world=work/"world"
    shutil.copytree(source,world)
    check(d.v.digest(source)==d.v.digest(world),"snapshot mismatch")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(d.PROPS,encoding="ascii")
    log=lab.WORK/("bridge138-"+j+".log")
    with log.open("wb") as stream,subprocess.Popen([lab.BIN/"java","-Dpolicy=C",*lab.FLAGS,
                "@"+lab.ARGS.as_posix(),"nogui"],cwd=work,stdin=subprocess.PIPE,stdout=stream,
                stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")

        def wait(marker,limit=45):
            end=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>end:
                    raise RuntimeError(f"{j} missing {marker} in {log.name}")
                time.sleep(.1)

        def send(*commands):
            print(*commands,sep="\n",file=p.stdin,flush=True)

        def sync(label,*commands):
            send(*commands,"say BARRIER_"+label)
            wait("BARRIER_"+label)

        def steps(n,total):
            send(f"tick step {n}")
            wait(f"LINE tick={total} ",15)
            sync("after_"+str(total),"data get storage chronon:line phase")

        try:
            wait("Done (",180)
            wait("CHRONON installed=2")
            sync("freeze","tick freeze")
            sync("arm","chronon_arm")
            wait("LINE armed=")
            if not j.endswith("resume"):
                steps(6,6)
                sync("off","setblock 6 5 2 minecraft:air")
                steps(1,7)
                sync("on","setblock 6 5 2 minecraft:redstone_block")
                steps(1,8)
            if not j.endswith("cut"):
                steps(8,8 if j.endswith("resume") else 16)
            sync("saved","save-all flush")
            # Freeze is still active. Stop can save again, so retain the observation *before* stop.
            (out/(j+"-flush.bin")).write_bytes(d.nbt.region((world/"region/r.0.0.mca").read_bytes())[0])
            shutil.copyfile(world/"data/command_storage_chronon.dat",out/(j+"-flush.dat"))
            send("stop")
            check(p.wait(timeout=90)==0,"exit")
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and "21.1.228" in text and
          not any(s in text for s in ("/ERROR]","Failed to save","Unknown or incomplete command")),"log "+j)
    (out/(j+".bin")).write_bytes(d.nbt.region((world/"region/r.0.0.mca").read_bytes())[0])
    shutil.copyfile(world/"data/command_storage_chronon.dat",out/(j+".dat"))
    lines=re.findall(r"(?:CHRONON |LINE |EV [BFRAX]\d |BARRIER_)[^\r\n]*",text)
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return world


def keep(path,built,jar,meta):
    # For local inspection only. Do not include the game, mappings file or third-party libraries.
    path.mkdir(parents=True,exist_ok=False)
    files=[built[1],jar,*built[2]]
    hashes={built[1].name:meta["host"],jar.name:meta["bridge"],**meta["modules"]}
    check(len(files)==len(hashes)==4,"roles")
    for source in files:
        dest=path/source.name
        shutil.copyfile(source,dest)
        check(lab.digest(dest)==hashes[source.name],"artifact")
    (path/"sha256.json").write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf8",newline="\n")


def run(out,artifacts=None):
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"configured server only")
    if artifacts is not None:
        check(not artifacts.exists() and not artifacts.resolve().is_relative_to(out.resolve())
              and not out.resolve().is_relative_to(artifacts.resolve()),"need separate fresh directories")
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        built=native.build(root)
        jar=bridge(root)
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                  flags=lab.FLAGS,properties=d.PROPS,sources=sources(),jobs=JOBS,base_world=BASE,neo=sorted(NEO),
                  args=lab.digest(lab.WORK/lab.ARGS),bridge=lab.digest(jar),host=lab.digest(built[1]),
                  libraries=[lab.digest(p) for p in built[0]],bundle=lab.digest(b.BUNDLE),mappings=lab.digest(b.MAPPINGS),
                  modules={p.name:lab.digest(p) for p in built[2]},worlds={})
        baseline=json.loads((native.EXP/"runs/manifest.json").read_text())
        check(all(meta[k]==baseline[k] for k in ("host","modules","bundle","mappings","libraries")),"changed provider")
        worlds={}
        for j in JOBS:
            src=worlds.get(BASE.get(j))
            w=neo(root,built,jar,j,src,out) if j in NEO else d.server(root,built,j,src,out)
            worlds[j]=w
            meta["worlds"][j]=d.v.digest(w)
        check(meta["sources"]==sources(),"drift")
        if artifacts is not None:
            keep(artifacts,built,jar,meta)
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--artifacts",type=Path,help="write the four tested research jars to a separate new directory")
    args=parser.parse_args()
    run(args.output,args.artifacts)
