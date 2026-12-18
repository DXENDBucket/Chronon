"""Two independently built producers, two shared receivers and one vanilla comparator."""
import argparse
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from unittest.mock import patch

import gates131_runs as d
from gates131_runs import b,lab,check,nbt,v,PROPS

EXP=lab.ROOT/"experiments/139"
JOBS=["seed","Pwhole","Cwhole","Uwhole","Pcut","Ccut","Presume","Cresume","inspect"]
BASE={j:("Cresume" if j=="inspect" else j[0]+"cut" if j.endswith("resume") else "seed") for j in JOBS[1:]}


def sources():
    return v.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                       (Path(__file__),Path(d.__file__),*sorted(EXP.glob("*.java")),EXP/"Shared.java.inc")}


def build(root):
    jars=b.unpack(root)
    agent=root/"Agent.java"
    raw=(b.EXP/"host/Agent.java").read_text(encoding="utf8")
    for old,new in (
        ("hooks.addTransformer(new Agent());","hooks.addTransformer(new Probe()); hooks.addTransformer(new Agent());"),
        ("world=new World(server);","world=new World(server); world.setup();"),
        ("for (TickModule m:modules) m.endTick(world,time);",
         "if (world.begin(time)) { for (TickModule m:modules) m.endTick(world,time); world.finish(); }")):
        check(raw.count(old)==1,"adapter")
        raw=raw.replace(old,new)
    agent.write_text(raw,encoding="utf8",newline="\n")
    world=root/"World.java"
    raw=(b.EXP/"host/World.java").read_text(encoding="utf8")
    world.write_text(raw[:raw.index("    public int input(")]+(EXP/"Shared.java.inc").read_text(encoding="utf8")+
                     "\n}\n",encoding="utf8",newline="\n")
    extra={"world.level.block.entity.ComparatorBlockEntity":["getOutputSignal()"],
           "world.inventory.AbstractContainerMenu":["getRedstoneSignalFromContainer(net.minecraft.world.Container)"],
           "world.level.block.state.BlockState":[],
           "world.level.block.ComparatorBlock":[
               "checkTickOnNeighbor(net.minecraft.world.level.Level,net.minecraft.core.BlockPos,net.minecraft.world.level.block.state.BlockState)"]}
    with patch.multiple(b,TYPES=b.TYPES+list(extra),METHODS=b.METHODS|{k.split(".")[-1]:s for k,s in extra.items()}):
        names=b.names()
    host=root/"chronon.jar"
    cmd=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
    subprocess.run([*cmd,"--add-exports",b.EXPORT,"-d",root/"classes","-cp",os.pathsep.join(map(str,jars)),
                    world,agent,b.EXP/"host/TickModule.java",EXP/"Probe.java"],check=True)
    b.jar(host,root/"classes",{"META-INF/MANIFEST.MF":b"Manifest-Version: 1.0\r\nPremain-Class: chronon.host.Agent\r\n\r\n",
                              "names.properties":names})
    mods=[]
    for name,provider in (("alpha","First"),("beta","Second")):
        subprocess.run([*cmd,"--release","21","-cp",host,"-d",root/name,EXP/(provider+".java")],check=True)
        mod=root/(name+".jar")
        b.jar(mod,root/name,{"META-INF/services/chronon.host.TickModule":f"{name}.{provider}\n".encode("ascii")})
        mods.append(mod)
    return jars,host,mods


def fixture():
    yield from lab.COMMANDS[:-1]
    yield "forceload add 0 0 15 15"
    for z in (4,10):
        for x in (2,5,8,11):
            yield f"setblock {x} 4 {z} minecraft:barrel"
            if x<8:
                yield f"item replace block {x} 4 {z} container.0 with minecraft:cobblestone 6"
    yield "setblock 9 3 4 minecraft:stone"
    yield "setblock 9 4 4 minecraft:comparator[facing=west]"


def snapshot(world,out,label):
    (out/(label+".bin")).write_bytes(nbt.region((world/"region/r.0.0.mca").read_bytes())[0])
    saved=world/"data/command_storage_chronon.dat"
    if saved.exists():
        shutil.copyfile(saved,out/(label+".dat"))


def server(root,built,job,source,out):
    jars,host,mods=built
    work=root/job
    (work/"mods").mkdir(parents=True)
    hook=job not in ("seed","inspect")
    if hook:
        for mod in mods:
            dst=work/"mods"/mod.name
            shutil.copyfile(mod,dst)
            check(lab.digest(mod)==lab.digest(dst),"provider")
    world=work/"world"
    if source:
        shutil.copytree(source,world)
        check(v.digest(source)==v.digest(world),"snapshot")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    log=lab.WORK/f"shared139-{root.name}-{job}.log"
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

        try:
            wait("Done (",150)
            if hook:
                wait("CHRONON installed=2")
            sync("freeze","tick freeze")
            if job=="seed":
                sync("placed",*fixture())
            elif hook:
                sync("arm","chronon_arm")
                wait("SH arm=",5)
                end=7 if job.endswith("cut") else 18
                start=7 if job.endswith("resume") else 0
                send(f"tick step {end-start}")
                wait(f"SH done={end} ",15)
            else:
                sync("inspect","data get storage chronon:shared phase","data get block 9 4 4 OutputSignal")
            sync("saved","save-all flush")
            snapshot(world,out,job+"-flush")
            send("stop")
            check(p.wait(timeout=90)==0,"server exit")
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and all(s not in text for s in
        ("/ERROR]","Failed to save","Unknown or incomplete command","neoforged.","ModLauncher","Fabric Loader")),
        "log "+job)
    snapshot(world,out,job)
    lines=re.findall(r"(?:CHRONON |SH |BARRIER_)[^\r\n]*",text)
    (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return world


def run(out):
    with patch.multiple(d,build=build,sources=sources,server=server,JOBS=JOBS,BASE=BASE):
        d.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
