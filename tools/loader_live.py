"""Install a local Chronon Demo 2 with three independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_demo as legacy
from loader_demo import lab,base,check

SRC=legacy.SRC/"live"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/FleetTest.java"
MODS=(("00-panel","Panel","breaker"),("01-breaker","Breaker","press"),("02-press","Press",""))
PROPS=legacy.shared.PROPS.replace("white-list=true","white-list=false").replace("enable-status=false","enable-status=true")+"""gamemode=creative
motd=Chronon / Beyond Laboratory / 1.21.1
online-mode=false
enforce-secure-profile=false
pvp=false
"""
# A new flat workshop only. Existing worlds never receive another fixture.
def fixture():
    yield "gamerule spawnRadius 0"
    yield "setworldspawn 7 -60 7 180"
    yield "forceload add 0 0 15 15"
    yield "fill 3 -61 2 12 -61 12 minecraft:polished_andesite"
    for z in (4,10):
        yield f"setblock 6 -60 {z} minecraft:barrel[facing=up]"
        yield f"setblock 7 -60 {z} minecraft:gold_block"
        yield f"setblock 8 -60 {z} minecraft:barrel[facing=up]"
        yield f"setblock 7 -59 {z} minecraft:lever[face=floor,facing=north,powered={'true' if z==10 else 'false'}]"
        yield f"setblock 9 -60 {z} minecraft:comparator[facing=west]"
        yield f"setblock 10 -60 {z} minecraft:redstone_lamp"
        for x,label in ((6,"COBBLE IN"),(8,"STONE OUT")):
            lines=["CHRONON",label,"A / FLEET" if z==4 else "B / LOCAL",""]
            texts=",".join("'"+json.dumps({"text":s},separators=(",",":"))+"'" for s in lines)
            tag="{front_text:{messages:["+texts+"],has_glowing_text:1b,color:'white'}}"
            yield f"setblock {x} -60 {z+(1 if z==4 else -1)} minecraft:spruce_sign[rotation={0 if z==4 else 8}]"+tag
    yield "item replace block 6 -60 10 container.0 with minecraft:cobblestone 16"
    yield "setblock 4 -60 7 minecraft:barrel[facing=up]"
    yield "item replace block 4 -60 7 container.0 with minecraft:cobblestone 64"
    yield "time set day"


def names():
    methods={k:list(v) for k,v in base.METHODS.items()}
    methods["MinecraftServer"]+=["getPlayerCount()"]
    methods["CommandSourceStack"]+=["sendSystemMessage(net.minecraft.network.chat.Component)"]
    methods["BlockableEventLoop"]+=["getPendingTasksCount()"]
    methods["CompoundTag"]+=["getIntArray(java.lang.String)","putIntArray(java.lang.String,int[])","contains(java.lang.String)"]
    methods.update(TickRateManager=["runsNormally()"],RandomizableContainerBlockEntity=["getLootTable()"],
                   ComparatorBlockEntity=["getOutputSignal()"],Component=["literal(java.lang.String)"])
    types=base.TYPES+["world.level.block.entity.RandomizableContainerBlockEntity",
                      "world.level.block.entity.ComparatorBlockEntity","network.chat.Component"]
    with patch.multiple(base,TYPES=types,METHODS=methods):
        return base.names()


def sources():
    paths=[Path(__file__),Path(legacy.__file__),Path(base.__file__),Path(lab.__file__),
           Path(legacy.shared.__file__),*JAVA,TEST,SRC/"live.py",*sorted((SRC/"mods").glob("*.java"))]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in paths}


def install(home):
    home=home.resolve()
    check(not home.exists(),"choose an unused installation folder")
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"use your accepted test host")
    ref=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(lab.digest(base.BUNDLE)==ref["bundle"] and lab.digest(base.MAPPINGS)==ref["mappings"],"game inputs")
    version=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    check('version "21' in version,"JDK 21")
    home.mkdir(parents=True)
    (home/"lib").mkdir()
    (home/"mods").mkdir()
    jars=base.unpack(home/"lib")
    check([lab.digest(j) for j in jars]==ref["libraries"],"library order")
    host=home/"chronon.jar"
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        root=Path(tmp)
        compiler=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
        subprocess.run([*compiler,"--add-exports",base.EXPORT,"-cp",os.pathsep.join(map(str,jars)),
                        "-d",root/"classes",*JAVA],check=True)
        base.jar(host,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Agent\r\n\r\n","live.properties":names()})
        api=[*compiler,"--release","21","-cp",host]
        subprocess.run([*api,"-d",root/"test",TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.FleetTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,SRC/"mods"/(cls+".java")],check=True)
            desc=f"api=2\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=2,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
