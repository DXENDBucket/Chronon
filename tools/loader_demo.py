"""Build one relocatable Chronon dedicated demo from verified local inputs. Never replace an installation."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import vanilla127_build as base
import shared139_runs as shared
import lease151_report as oracle
from vanilla127_build import lab,check

SRC=lab.ROOT/"chronon-loader"
JAVA=sorted((SRC/"src").glob("*.java"))
PLAN=SRC/"tests/PlanTest.java"
BOOT=SRC/"runtime/chronon.py"
PARSER=Path(shared.nbt.__file__)
# Deliberately reverse the filename order. The Java scheduler must resolve the graph.
PROVIDERS=(
    ("00-beta","beta.Second","relay",shared.EXP/"Second.java"),
    ("01-relay","bridge.Relay","alpha",lab.ROOT/"experiments/151/Relay.java"),
    ("02-alpha","alpha.First","",shared.EXP/"First.java")
)


def sources():
    return shared.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
              for p in [*JAVA,PLAN,BOOT,PARSER,Path(__file__),Path(shared.__file__),Path(oracle.__file__),
                        Path(oracle.base.__file__),Path(oracle.prior.__file__),*(entry[3] for entry in PROVIDERS)]}


def expected():
    rows=[[(6,6,0,0),0,0]]
    for t,(_,slots,signal,due) in enumerate(oracle.model("C"),1):
        check(sum(slots)==12,"mass")
        rows.append([slots,signal,due-t if due else 0])
    return json.dumps(rows)+"\n"


def runtime():
    # Embed only the standard library reader. Keep its research imports out of the installed program.
    parser=PARSER.read_text(encoding="utf8")
    head,sep,rest=parser.partition("from deadline_report import require")
    check(sep and "\ndef contents(" in rest,"reader layout")
    source=BOOT.read_text(encoding="utf8")
    anchor="# NBT_READER"
    check(source.count(anchor)==1,"reader anchor")
    return source.replace(anchor,head+rest.split("\ndef contents(")[0].rstrip())


def names():
    extra={"world.level.block.entity.ComparatorBlockEntity":["getOutputSignal()"],
           "world.inventory.AbstractContainerMenu":["getRedstoneSignalFromContainer(net.minecraft.world.Container)"],
           "world.level.block.state.BlockState":[],
           "world.level.block.entity.BaseContainerBlockEntity":[],
           "world.level.block.ComparatorBlock":[
               "checkTickOnNeighbor(net.minecraft.world.level.Level,net.minecraft.core.BlockPos,net.minecraft.world.level.block.state.BlockState)"]}
    methods=base.METHODS|{k.split(".")[-1]:v for k,v in extra.items()}
    methods.update(BarrelBlockEntity=["getItems()"],TickRateManager=["runsNormally()","setFrozen(boolean)"])
    with patch.multiple(base,TYPES=base.TYPES+list(extra),METHODS=methods):
        return base.names()


def install(dest):
    dest=dest.resolve()
    check(not dest.exists(),"choose a new demo directory")
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"configured local host only")
    reference=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    for k,p in (("bundle",base.BUNDLE),("mappings",base.MAPPINGS)):
        check(lab.digest(p)==reference[k],"wrong "+k)
    java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    check('version "21' in java,"use JDK 21")
    dest.mkdir(parents=True)
    (dest/"lib").mkdir()
    (dest/"mods").mkdir()
    jars=base.unpack(dest/"lib")
    check([lab.digest(j) for j in jars]==reference["libraries"],"runtime libraries")
    host=dest/"chronon.jar"
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder=Path(tmp)
        compiler=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
        subprocess.run([*compiler,"--add-exports",base.EXPORT,"-d",folder/"classes",
                        "-cp",os.pathsep.join(map(str,jars)),*JAVA],check=True)
        base.jar(host,folder/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.host.Agent\r\n\r\n","names.properties":names()})
        subprocess.run([*compiler,"--release","21","-cp",host,"-d",folder/"test",PLAN],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,folder/"test"])),
                        "chronon.host.PlanTest"],check=True)
        for filename,provider,after,src in PROVIDERS:
            classes=folder/filename
            subprocess.run([*compiler,"--release","21","-cp",host,"-d",classes,src],check=True)
            descriptor=f"api=1\nid={filename[3:]}\nprovider={provider}\nafter={after}\n"
            base.jar(dest/"mods"/(filename+".jar"),classes,{
                "META-INF/services/chronon.host.TickModule":(provider+"\n").encode("ascii"),
                "META-INF/chronon.properties":descriptor.encode("ascii")})
    for name,enabled in (("chronon",True),("vanilla",False)):
        flags=base.flags([j.relative_to(dest) for j in jars],host.name,enabled)
        (dest/(name+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                         encoding="ascii",newline="\n")
    (dest/"chronon.py").write_text(runtime(),encoding="utf8",newline="\n")
    (dest/"expected.json").write_text(expected(),encoding="ascii",newline="\n")
    (dest/"demo.properties").write_text(shared.PROPS,encoding="ascii",newline="\n")
    (dest/"fixture.txt").write_text("\n".join(shared.fixture())+"\n",encoding="ascii",newline="\n")
    lock=dict(version="1.21.1",format=1,files=lab.manifest(dest),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",dest/"eula.txt")
    (dest/"install.json").write_text(json.dumps(lock,sort_keys=True,indent=2)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    root=parser.parse_args().output
    install(root)
    print(f'python -S -X utf8 "{root/"chronon.py"}" --until 8')
