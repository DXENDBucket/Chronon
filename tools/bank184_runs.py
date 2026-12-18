"""Compare contiguous bank storage with an ordered sparse ledger, including an actual auto-save."""
import argparse
import gzip
from pathlib import Path
import re
import shutil
import tempfile
from unittest.mock import patch

import observe182_runs as prev
from observe182_runs import lab,build,qa,check

EXP=lab.ROOT/"experiments/184"
EXTRA=[EXP/(name+".java") for name in ("Dense","Trial","Watch")]
JOBS=[str(i)+a for i,order in enumerate(("PD","DP","PD")) for a in order]
BASE_NAMES=build.names


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*EXTRA,Path(__file__))}


def names():
    text=build.base.MAPPINGS.read_text(encoding="utf8")
    def cls(owner):
        return text.split("\nnet.minecraft."+owner+" -> ")[1].split(":\n",1)[0].replace(".","/")
    def method(owner,signature):
        section=text.split("\nnet.minecraft."+owner+" -> ")[1]
        block=re.split(r"\n[^ #\n]",section,maxsplit=1)[0]
        key,=re.findall(re.escape(signature)+r" -> (\w+)",block)
        return key
    package="world.level.chunk.storage."
    storage=package+"RegionFileStorage"
    region=package+"RegionFile"
    pos="L"+cls("world.level.ChunkPos")+";"
    items=dict(regionClass=cls(region),storageClass=cls(storage),
       regionDesc="("+pos+"Ljava/nio/ByteBuffer;)V",storageDesc="("+pos+"L"+cls("nbt.CompoundTag")+";)V",
       regionMethod=method(region,"void write(net.minecraft.world.level.ChunkPos,java.nio.ByteBuffer)"),
       storageMethod=method(storage,"void write(net.minecraft.world.level.ChunkPos,net.minecraft.nbt.CompoundTag)"),
       saveMethod=method("server.MinecraftServer","boolean saveEverything(boolean,boolean,boolean)"),saveDesc="(ZZZ)Z")
    return BASE_NAMES()+"".join(k+"="+v+"\n" for k,v in items.items()).encode("ascii")


def adapted(folder):
    paths=list(EXTRA)
    changes={
        "Ledger.java":[("final class Ledger","class Ledger"),("private static int checksum","static int checksum")],
        "Agent.java":[("        jvm.addTransformer(new Agent());",
                       "        if(capture) Watch.install(jvm);\n        jvm.addTransformer(new Agent());"),
                      ("if(e.step==1) epoch=start;", "if(e.step==1) Watch.epoch=epoch=start;")]}
    for file in build.JAVA:
        if file.name=="Trial.java": continue
        if file.name not in changes:
            paths.append(file)
            continue
        code=file.read_text(encoding="utf8")
        for old,new in changes[file.name]:
            check(code.count(old)==1,"anchor")
            code=code.replace(old,new)
        dst=folder/file.name
        dst.write_text(code,encoding="utf8",newline="\n")
        paths.append(dst)
    test=folder/build.TEST.name
    test.write_text(build.TEST.read_text(encoding="utf8").replace("        var b=new Ledger(4,0,1);",
                    "        Dense.differential();\n        var b=new Ledger(4,0,1);"),encoding="utf8",newline="\n")
    check("Dense.differential()" in test.read_text(),"oracle")
    return paths,test


def sample(home,out,j,port):
    opts=["-Dchronon.capture=true","-Dchronon.qa.trial=true","-Dchronon.scan=true",
          "-Xlog:gc:file=trial-gc.log:uptimenanos,tags"]
    if j[-1]=="D": opts.append("-Dchronon.dense=true")
    with qa.Server(home,port,"trial",*opts) as s:
        s.sync("tick sprint 6500t","chronon trial")
        s.wait("LIVE complete ",timeout=270)
        s.wait("Sprint completed",timeout=30)
        s.sync("save-all flush")
    log=s.read()
    check("joined the game" not in log and "left the game" not in log,"players")
    check(sorted(re.findall(r"WATCH184 (\w+)",log))==["region","save","storage"],"hook verification")
    clean=re.findall(r"(?:LIVE (?:ready |complete |module=|tickHook=)|Sprint completed|All dimensions are saved)[^\r\n]*",log)
    (out/(j+".txt")).write_text("\n".join(clean)+"\n",encoding="ascii",newline="\n")
    for name,suffix in (("live",""),("watch","-io")):
        (out/(j+suffix+".csv.gz")).write_bytes(gzip.compress((home/(name+".csv")).read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)
    if (home/"automatic.dat").exists():
        shutil.copyfile(home/"automatic.dat",out/(j+"-auto.dat"))


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        paths,test=adapted(Path(tmp))
        with patch.multiple(build,JAVA=paths,TEST=test,names=names),patch.multiple(
                prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
