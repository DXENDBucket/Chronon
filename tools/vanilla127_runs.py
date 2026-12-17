"""Clean dedicated server with the original Mojang payload, optional agent, optional external module."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import entity_nbt as nbt
import vanilla127_build as b
from vanilla127_build import EXP,lab,check

JOBS=("seed","bare","empty","cut","resume","inspect","whole")
HOOK={"empty","cut","resume","whole"}
ACTIVE=HOOK-{"empty"}
POINTS=[(2+3*(i%4),2+3*(i//4)) for i in range(8)]
BASE={"bare":"seed","empty":"seed","cut":"seed","resume":"cut","whole":"seed","inspect":"resume"}
PROPS=(lab.PROPS+"spawn-protection=0\n"+
       'generator-settings={"biome":"minecraft:plains","layers":[{"block":"minecraft:bedrock","height":1},'
       '{"block":"minecraft:dirt","height":2},{"block":"minecraft:grass_block","height":1}]}\n')


def sources():
    return b.inputs() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                         (Path(__file__),Path(nbt.__file__))}


def digest(world):
    return hashlib.sha256(repr(sorted(lab.manifest(world).items())).encode()).hexdigest()


def fixture():
    for command in lab.COMMANDS[:-1]:
        yield command
    yield "forceload add 0 0 15 15"
    for x,z in POINTS:
        for y,block in ((4,"barrel"),(5,"barrel"),(6,"hopper[facing=down]"),(7,"barrel")):
            yield f"setblock {x} {y} {z} minecraft:{block}"
        yield f"setblock {x+1} 5 {z} minecraft:redstone_block"
        yield f"item replace block {x} 7 {z} container.0 with minecraft:cobblestone 1"


def server(folder,built,job,source,out):
    jars,host,mod=built
    work=folder/job
    work.mkdir()
    mods=work/"mods"
    mods.mkdir()
    if job in ACTIVE:
        shutil.copyfile(mod,mods/mod.name)
    world=work/"world"
    if source:
        shutil.copytree(source,world)
        check(digest(source)==digest(world),"starting world")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    log=lab.WORK/f"plain127-{job}.log"
    argv=b.flags(jars,host,job in HOOK)
    (work/"args.txt").write_text("\n".join('"'+v.replace("\\","/")+'"' for v in argv),encoding="utf8")
    print("Launching",job,flush=True)
    with log.open("wb") as stream, subprocess.Popen([lab.BIN/"java","@args.txt"],
            cwd=work,stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,text=True,
            encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")

        def wait(marker,limit=75):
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
            wait(f"LINE tick={total} ",15)
            sync("after_"+str(total),"data get storage chronon:line phase")

        def finish(prefix):
            sync("cut_power","setblock 6 5 2 minecraft:air","chronon_cancel")
            steps(3,prefix+3)
            sync("restore","setblock 6 5 2 minecraft:redstone_block")
            steps(3,prefix+6)

        try:
            wait("Done (",150)
            if job in HOOK:
                wait("CHRONON installed="+str(int(job in ACTIVE)))
            sync("freeze","tick freeze")
            if job=="seed":
                sync("placed",*fixture())
                sync("flow","tick step 50")
                # Wait for the last native transfer, then let the complete step interval drain.
                time.sleep(3.0)
                conditions=" ".join(f"if items block {x} 5 {z} container.0 minecraft:cobblestone" for x,z in POINTS)
                send("execute "+conditions+" run say ALL_FED")
                wait("ALL_FED",15)
            elif job in ACTIVE:
                sync("arm","chronon_arm")
                wait("LINE armed=",5)
                if job!="resume":
                    steps(5,5)
                if job!="cut":
                    finish(0 if job=="resume" else 5)
            elif job in ("bare","empty"):
                sync("control","tick step 11")
                time.sleep(1.2)
            else:
                sync("inspect","data get storage chronon:line phase","data get block 2 4 2 Items")
            sync("saved","save-all flush")
            send("stop")
            check(p.wait(timeout=90)==0,"server exit")
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and "/ERROR]" not in text and "Failed to save" not in text
          and "Unknown or incomplete command" not in text and ("CHRONON tickHook=1" in text)==(job in HOOK)
          and text.count("CHRONON module=example.LineModule")==int(job in ACTIVE),"log "+job)
    check(not any(pkg in text for pkg in ("neoforged.","ModLauncher","Fabric Loader")),"unexpected loader")
    region=nbt.region((world/"region/r.0.0.mca").read_bytes())
    (out/(job+".bin")).write_bytes(region[0])
    saved=world/"data/command_storage_chronon.dat"
    if saved.exists():
        shutil.copyfile(saved,out/(job+".dat"))
    lines=[m.group() for m in re.finditer(r"(?:CHRONON |LINE |BARRIER_|ALL_FED)[^\r\n]*",text)]
    (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return world


def run(out):
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"configured test server required")
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        built=b.build(root)
        jars,host,mod=built
        cp=os.pathsep.join(map(str,(host,mod,root/"tests")))
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-cp",cp,
                        "-d",root/"tests",EXP/"tests/LineCheck.java"],check=True)
        (out/"scalar.txt").write_bytes(subprocess.check_output(
            [lab.BIN/"java","-cp",cp,"example.LineCheck"]).replace(b"\r\n",b"\n"))
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],
                  stderr=subprocess.STDOUT,text=True),flags=lab.FLAGS,properties=PROPS,sources=sources(),
                  libraries=[lab.digest(p) for p in jars],bundle=lab.digest(b.BUNDLE),mappings=lab.digest(b.MAPPINGS),
                  host=lab.digest(host),module=lab.digest(mod),jobs=JOBS,base_world=BASE,worlds={})
        worlds={}
        for j in JOBS:
            world=worlds[j]=server(root,built,j,worlds.get(BASE.get(j)),out)
            meta["worlds"][j]=digest(world)
        check(meta["sources"]==sources(),"sources changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
