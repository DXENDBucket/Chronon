"""Install a local Chronon Demo 7 with six independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_buildable as previous_build
import loader_direct as direct
import loader_industrial as industrial
import loader_demo as legacy
from loader_demo import lab,base,check

SRC=legacy.SRC/"network"
ACCESS=SRC/"src/Access.java"
MAPPED=SRC/"src/MappedAccess.java.in"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/LedgerTest.java"
MODS=(("03-outlet","Outlet","panel"),("00-panel","Panel","breaker"),("01-breaker","Breaker","mill"),
      ("02-mill","Mill","kiln"),("04-kiln","Kiln",""),("05-cable","Cable","outlet"))
PROPS=legacy.shared.PROPS.replace("white-list=true","white-list=false").replace("enable-status=false","enable-status=true")+"""gamemode=survival
motd=Chronon / Copper Network / 1.21.1
online-mode=false
enforce-secure-profile=false
pvp=false
"""
def fixture():
    yield from previous_build.fixture()
    # Demonstration trunk between the four existing ports, with each press
    # initially assigned to itself. The hopper side stays clear.
    yield "fill 7 -61 2 7 -61 12 minecraft:waxed_copper_block"
    for slot,(item,n) in enumerate((("waxed_copper_block",64),("waxed_copper_block",64),
                                  ("diamond_pickaxe",1),("charcoal",32)),23):
        yield f"item replace block 4 -60 7 container.{slot} with minecraft:{item} {n}"
    # Renewable feedstock via vanilla tree farming, smelting and a cobble generator.
    yield "setblock 1 -60 7 minecraft:barrel[facing=up]"
    for i,(item,n) in enumerate((("oak_sapling",32),("bone_meal",64),("dirt",64),("water_bucket",1),
                               ("lava_bucket",1),("water_bucket",1),("furnace",4),("oak_log",32))):
        yield f"item replace block 1 -60 7 container.{i} with minecraft:{item} {n}"
    # Expansion crates. Set inventories in a single world-creation command per crate.
    for z,item,stacks in ((2,"gold_block",16),(3,"barrel",27),(4,"barrel",5),(5,"hopper",16),
                          (8,"waxed_copper_block",27),(9,"waxed_copper_block",27),
                          (10,"waxed_copper_block",27),(11,"lever",16),(12,"comparator",16)):
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:'+item+'",count:64}' for i in range(stacks))
        yield f"setblock 0 -60 {z} minecraft:barrel[facing=up]"+'{Items:['+slots+']}'


def provider(cls):
    return SRC/"mods/Cable.java" if cls=="Cable" else industrial.provider(cls)


def names():
    methods=base.METHODS|{"Items":[*base.METHODS["Items"],"CHARCOAL"]}
    with patch.object(base,"METHODS",methods):
        props=previous_build.names()
    lines=base.MAPPINGS.read_text(encoding="utf8").split("\nnet.minecraft.world.level.block.Blocks -> ")[1]
    key,=[s.split(" -> ")[1] for s in lines.splitlines() if s.startswith("    net.minecraft.world.level.block.Block WAXED_COPPER_BLOCK -> ")]
    return props+("WAXED_COPPER_BLOCK="+key+"\n").encode("ascii")


def sources():
    return direct.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in [Path(__file__),*JAVA,MAPPED,TEST,SRC/"live.py",SRC/"mods/Cable.java"]}


def compile_sources(folder):
    # Preserve the normal 197 production access and post-write conditions.
    with patch.multiple(direct,ACCESS=ACCESS,MAPPED=MAPPED):
        originals=direct.compile_sources(folder)
    adapter=folder/"Adapter.java"
    body=adapter.read_text(encoding="utf8")
    for old,new in (
        ("final class Adapter {","final class Adapter implements Trunks.Reader {"),
        ("raw=new Object[4]","raw=new Object[5]"),
        ("Registry.Recipe[] recipes)","Registry.Recipe[] recipes,Registry.Trunk trunk)"),
        ("    private final Thread owner=", """    private final Object conductor;
    public boolean cable(int x,int y,int z) { return direct.cable(level,x,y,z,conductor); }
    private final Thread owner="""),
        ("        raw[3]=", """        conductor=type("Blocks").getField(names.getProperty(trunk.conductor())).get(null);
        raw[4]=items.getField(names.getProperty(trunk.auxiliaryFuel())).get(null);
        raw[3]="""),("chronon:buildable","chronon:network"),
        ("int kind=slot&3;","int material=slot&7,kind=material==4?3:material;"),
        ("if((slot>>>2)==0)","if((slot>>>3)==0)"),
        ("change(p.in,box,i,raw[kind],(slot>>>2)-1);","change(p.in,box,i,raw[material],(slot>>>3)-1);")):
        check(body.count(old)==1,"adapter "+old)
        body=body.replace(old,new)
    adapter.write_text(body,encoding="utf8",newline="\n")
    return [*JAVA,*(p for p in originals if p.name in ("Agent.java","Adapter.java","MappedAccess.java"))]


def install(home,extra=None):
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
        paths=compile_sources(root)
        if extra is not None: paths=extra(paths,root)
        compiler=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
        subprocess.run([*compiler,"--add-exports",base.EXPORT,"-cp",os.pathsep.join(map(str,jars)),
                        "-d",root/"classes",*paths],check=True)
        base.jar(host,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Agent\r\n\r\n","live.properties":names()})
        api=[*compiler,"--release","21","-cp",host]
        subprocess.run([*api,"-d",root/"test",TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.LedgerTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,provider(cls)],check=True)
            desc=f"api=7\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=7,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
