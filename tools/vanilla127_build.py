"""Build a tiny Java 21 host and separate SPI provider. Use only local Mojang inputs."""
import argparse
import hashlib
import os
import subprocess
import zipfile
from pathlib import Path

import lab
from line48_runs import check

EXP=lab.ROOT/"experiments/127"
BASE=lab.LIB/"net/minecraft/server"
BUNDLE=BASE/"1.21.1/server-1.21.1.jar"
MAPPINGS=BASE/"1.21.1-20240808.144430/server-1.21.1-20240808.144430-mappings.txt"
EXPORT="java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
TYPES=[
    "server.MinecraftServer","util.thread.BlockableEventLoop","commands.CommandSourceStack",
    "commands.Commands","world.level.Level","world.TickRateManager","core.BlockPos",
    "world.level.SignalGetter","world.level.block.entity.BarrelBlockEntity","world.Container",
    "world.item.Items","world.item.ItemStack","world.level.ItemLike","core.component.DataComponentPatch",
    "nbt.CompoundTag","world.level.storage.CommandStorage","resources.ResourceLocation"]
METHODS={
    "MinecraftServer":["tickServer(java.util.function.BooleanSupplier)","overworld()","getCommands()",
                       "getCommandStorage()","tickRateManager()"],
    "BlockableEventLoop":["isSameThread()"],"Commands":["getDispatcher()"],
    "CommandSourceStack":["hasPermission(int)"],"TickRateManager":["runsNormally()"],
    "Level":["getGameTime()","isLoaded(net.minecraft.core.BlockPos)","getBlockEntity(net.minecraft.core.BlockPos)"],
    "SignalGetter":["hasNeighborSignal(net.minecraft.core.BlockPos)"],
    "Container":["getItem(int)","setItem(int,net.minecraft.world.item.ItemStack)","setChanged()"],
    "ItemStack":["getItem()","isEmpty()","getComponentsPatch()","getCount()"],
    "DataComponentPatch":["isEmpty()"],
    "ResourceLocation":["parse(java.lang.String)"],
    "CommandStorage":["get(net.minecraft.resources.ResourceLocation)",
                      "set(net.minecraft.resources.ResourceLocation,net.minecraft.nbt.CompoundTag)"],
    "CompoundTag":["getLong(java.lang.String)","putLong(java.lang.String,long)","copy()"],
    "Items":["STONE","COBBLESTONE"]}


def inputs():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
            (Path(__file__),Path(lab.__file__),*sorted(EXP.glob("*/*.java")))}


def names():
    want={"net.minecraft."+s:s.split(".")[-1] for s in TYPES}
    props={}
    owner=None
    for line in MAPPINGS.read_text(encoding="utf8").splitlines():
        if line.startswith("#"):
            continue
        if line and not line.startswith(" "):
            name,code=line[:-1].split(" -> ")
            owner=want.get(name)
            if owner:
                props[owner]=code
        elif owner and " -> " in line:
            desc,value=line.strip().split(" -> ")
            signature=desc.split()[-1].split(":")[0]
            if signature not in METHODS.get(owner,()):
                continue
            key=signature.split("(")[0]
            if key=="copy" and "net.minecraft.nbt.CompoundTag copy()" not in desc:
                continue
            key={("ItemStack","getItem"):"item",("DataComponentPatch","isEmpty"):"plain"}.get((owner,key),key)
            check(key not in props,"ambiguous "+key)
            props[key]=value
            props[key+".owner"]=owner
    check(len(props)==len(TYPES)+2*sum(map(len,METHODS.values())),"incomplete mapping")
    return "".join(f"{k}={v}\n" for k,v in sorted(props.items())).encode("ascii")


def unpack(folder):
    jars=[]
    with zipfile.ZipFile(BUNDLE) as z:
        for kind in ("versions","libraries"):
            for line in z.read(f"META-INF/{kind}.list").decode().splitlines():
                sha,artifact,entry=line.split("\t")
                check("neoforged" not in artifact and "fabricmc" not in artifact,"foreign dependency")
                raw=z.read(f"META-INF/{kind}/"+entry)
                check(hashlib.sha256(raw).hexdigest()==sha,"bundle hash")
                dest=folder/f"{len(jars)}.jar"
                dest.write_bytes(raw)
                jars.append(dest)
    return jars


def jar(path,classes,resources):
    with zipfile.ZipFile(path,"w") as z:
        for key,data in resources.items():
            z.writestr(zipfile.ZipInfo(key),data)
        for file in sorted(classes.rglob("*.class")):
            z.writestr(zipfile.ZipInfo(file.relative_to(classes).as_posix()),file.read_bytes())


def build(folder):
    jars=unpack(folder)
    host=folder/"chronon.jar"
    mod=folder/"line.jar"
    args=[lab.BIN/"javac","-encoding","UTF-8","-proc:none"]
    subprocess.run([*args,"--add-exports",EXPORT,"-d",folder/"classes","-cp",os.pathsep.join(map(str,jars)),
                    *sorted((EXP/"host").glob("*.java"))],check=True)
    jar(host,folder/"classes",{"META-INF/MANIFEST.MF":b"Manifest-Version: 1.0\r\nPremain-Class: chronon.host.Agent\r\n\r\n",
                                "names.properties":names()})
    subprocess.run([*args,"--release","21","-cp",host,"-d",folder/"module",*sorted((EXP/"mod").glob("*.java"))],
                   check=True)
    jar(mod,folder/"module",{"META-INF/services/chronon.host.TickModule":b"example.LineModule\n"})
    return jars,host,mod


def flags(jars,host,hook):
    agent=["--add-exports",EXPORT,"-javaagent:"+str(host)] if hook else []
    return [*lab.FLAGS,*agent,"-cp",os.pathsep.join(map(str,jars)),"net.minecraft.server.Main","nogui"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    folder=parser.parse_args().directory.resolve()
    folder.mkdir(parents=True,exist_ok=False)
    build(folder)
