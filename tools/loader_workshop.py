"""Install a local Chronon Demo 3 with four independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_live as previous
import loader_demo as legacy
from loader_demo import lab,base,check

SRC=legacy.SRC/"workshop"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/BatchTest.java"
MODS=(("03-outlet","Outlet","panel"),("00-panel","Panel","breaker"),("01-breaker","Breaker","press"),("02-press","Press",""))
PROPS=legacy.shared.PROPS.replace("white-list=true","white-list=false").replace("enable-status=false","enable-status=true")+"""gamemode=survival
motd=Chronon / Beyond Representation / 1.21.1
online-mode=false
enforce-secure-profile=false
pvp=false
"""
# A new flat workshop only. Existing worlds never receive another fixture.
def fixture():
    yield from previous.fixture()
    yield "setblock 8 -60 7 minecraft:barrel[facing=up]"
    yield "setblock 8 -60 6 minecraft:gold_block"
    yield "setblock 8 -59 6 minecraft:lever[face=floor,facing=south,powered=false]"
    yield "setblock 9 -60 7 minecraft:comparator[facing=west]"
    yield "setblock 10 -60 7 minecraft:redstone_lamp"
    texts=",".join("'"+json.dumps({"text":s},separators=(",",":"))+"'" for s in
                   ("FLEET OUT","/chronon demo","Stop export","with lever"))
    yield "setblock 8 -60 8 minecraft:spruce_sign[rotation=0]{front_text:{messages:["+texts+"],has_glowing_text:1b}}"
    yield "setblock 5 -60 7 minecraft:crafting_table"
    yield "item replace block 4 -60 7 container.1 with minecraft:iron_pickaxe"
    yield "item replace block 4 -60 7 container.2 with minecraft:hopper 4"
    yield "item replace block 4 -60 7 container.3 with minecraft:barrel 4"


def provider(cls):
    return (SRC if cls=="Outlet" else previous.SRC)/"mods"/(cls+".java")


def sources():
    paths=[Path(__file__),Path(previous.__file__),Path(legacy.__file__),Path(base.__file__),Path(lab.__file__),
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
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Agent\r\n\r\n","live.properties":previous.names()})
        api=[*compiler,"--release","21","-cp",host]
        subprocess.run([*api,"-d",root/"test",TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.BatchTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,provider(cls)],check=True)
            desc=f"api=3\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=3,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
