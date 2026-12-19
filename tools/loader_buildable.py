"""Install a local Chronon Demo 6 with five independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_industrial as industrial
import loader_foundry as foundry
import loader_live as previous
import loader_demo as legacy
from loader_demo import lab,base,check

SRC=legacy.SRC/"buildable"
JAVA=sorted((SRC/"src").glob("*.java"))+[industrial.SRC/"src"/f for f in ("Agent.java","Module.java")]
TEST=SRC/"tests/LedgerTest.java"
MODS=(("03-outlet","Outlet","panel"),("00-panel","Panel","breaker"),("01-breaker","Breaker","mill"),
      ("02-mill","Mill","kiln"),("04-kiln","Kiln",""))
PROPS=legacy.shared.PROPS.replace("white-list=true","white-list=false").replace("enable-status=false","enable-status=true")+"""gamemode=survival
motd=Chronon / Beyond Ownership / 1.21.1
online-mode=false
enforce-secure-profile=false
pvp=false
"""
def fixture():
    yield from industrial.fixture()
    # Extra construction materials, all in the starter barrel.
    for slot,(item,n) in enumerate((("gold_block",32),("barrel",60),("barrel",4),("lever",32),
                                  ("comparator",32),("redstone_lamp",32),("hopper",28),
                                  ("iron_pickaxe",1),("iron_axe",1),("redstone",64),
                                  ("cobblestone",64),("coal",64),("cobbled_deepslate",64),
                                  ("coal",64),("cooked_beef",32),("stone_bricks",64)),7):
        yield f"item replace block 4 -60 7 container.{slot} with minecraft:{item} {n}"


def provider(cls):
    return industrial.provider(cls)


def names():
    types=base.TYPES+["world.level.block.Blocks","world.level.block.state.BlockBehaviour$BlockStateBase"]
    methods=base.METHODS|{"Blocks":["GOLD_BLOCK"],"BlockBehaviour$BlockStateBase":["getBlock()"],
                          "Level":[*base.METHODS["Level"],"getBlockState(net.minecraft.core.BlockPos)"]}
    with patch.multiple(base,TYPES=types,METHODS=methods):
        return industrial.names()


def sources():
    paths=[Path(__file__),Path(industrial.__file__),Path(foundry.__file__),Path(previous.__file__),Path(legacy.__file__),Path(base.__file__),Path(lab.__file__),
           Path(legacy.shared.__file__),*JAVA,TEST,SRC/"live.py",*(provider(cls) for _,cls,_ in MODS)]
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
                        "chronon.live.LedgerTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,provider(cls)],check=True)
            desc=f"api=6\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=6,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
