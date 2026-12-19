"""Attribute the player delta on the 206 world. All clients use fresh isolated game directories."""
import argparse
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
import grid206_runs as g
from grid206_runs import n,build,phase,lab,check,client,qa,nbt,modified

EXP=lab.ROOT/"experiments/207"
SCOPE=EXP/"Scope.java"
JOBS="0N 0B 0C 0F 1B 1N 0A 0M 2N 2B".split()
EXTRA=[
    ("player","server.level.ServerPlayer","tick"),
    ("drive","server.level.ServerPlayer","doTick"),
    ("session","server.network.ServerGamePacketListenerImpl","tick"),
    ("chunkSend","server.network.PlayerChunkSender","sendNextChunks"),
    ("track","server.level.ServerEntity","sendChanges"),
    ("updates","server.level.ChunkMap","updateChunkTracking"),
    ("census","world.level.NaturalSpawner","createState"),
    ("spawns","world.level.NaturalSpawner","spawnForChunk"),
    ("near","server.level.ChunkMap","anyPlayerCloseEnoughForSpawning"),
    ("broadcast","server.level.ChunkHolder","broadcastChanges"),
    ("use","server.level.ServerPlayerGameMode","useItemOn"),
]
COUNTS={"ticks","spawns","near","broadcast","use"}
SPECIAL=["entityMap","mapSave","decoder","encoder"]


def sites():
    with patch.object(phase,"SITES",phase.SITES+EXTRA):
        for row in phase.sites():
            yield row+(" count" if row.split()[0] in COUNTS else "")
    text=build.base.MAPPINGS.read_text(encoding="utf8")
    for key,cls,signature,desc in [
        ("entityMap","server.level.ChunkMap","tick()","()V"),
        ("mapSave","server.level.ChunkMap","tick(java.util.function.BooleanSupplier)","(Ljava/util/function/BooleanSupplier;)V"),
        ("decoder","network.PacketDecoder","decode(io.netty.channel.ChannelHandlerContext,io.netty.buffer.ByteBuf,java.util.List)",
         "(Lio/netty/channel/ChannelHandlerContext;Lio/netty/buffer/ByteBuf;Ljava/util/List;)V"),
        # The concrete method chops its locals before return. The bridge retains ByteBuf.
        ("encoder","network.PacketEncoder","encode(io.netty.channel.ChannelHandlerContext,java.lang.Object,io.netty.buffer.ByteBuf)",
         "(Lio/netty/channel/ChannelHandlerContext;Ljava/lang/Object;Lio/netty/buffer/ByteBuf;)V")]:
        body=text.split("\nnet.minecraft."+cls+" -> ")[1].split("\nnet.minecraft.")[0]
        owner=body.split(":")[0]
        method,=[line.split(" -> ")[1] for line in body.splitlines() if "void "+signature+" -> " in line]
        yield f"{key} {owner} {method}{desc}"


def instrument(paths,root):
    files=g.instrument(paths,root)
    raw=g.PROBE.read_text(encoding="utf8")
    return [*modified(files,root,{
        "Agent.java":[("        jvm.addTransformer(new Agent());","        Scope.premain(args,jvm);\n        jvm.addTransformer(new Agent());")],
        "Probe.java":[(raw[raw.index("final class Scope"):raw.index("final class Probe")],""),
                  ("String[] keys=","String[] keys=Scope.keys("),('".split(",");','".split(","));'),
                  ("        if(n==rows.length) {","        Scope.copy(r);\n        if(n==rows.length) {")]}),SCOPE]


def sources():
    return g.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (SCOPE,Path(__file__))}


def install(seed):
    # LedgerTest initializes the probe via its encoded-payload counter.
    with patch.dict(os.environ,JDK_JAVA_OPTIONS="--add-exports="+build.base.EXPORT):
        server=build.install(seed,extra=instrument)
    vc,sdk=phase.native(seed.parent)
    shutil.copyfile(seed.parent/"counter.dll",seed/"counter.dll")
    (seed/"sites.txt").write_text("\n".join(sites())+"\n",encoding="ascii",newline="\n")
    return server|{"counter.dll":lab.digest(seed/"counter.dll"),"compiler":vc,"sdk":sdk,"sites.txt":lab.digest(seed/"sites.txt")}


def launch(stack,home,args,port,who):
    with patch.multiple(client,VERSION=n.VERSION,PLAYER=who):
        c=client.Client(home/who,*args,port)
    if who=="Menu":
        c.cmd=c.cmd.split(" --quickPlayMultiplayer ")[0]
        check("quickPlay" not in c.cmd,"launch title screen")
    if who=="ChrononTwo":
        c.cmd=c.cmd.replace("894d8a537f15495491d47615b33090ae","894d8a537f15495491d47615b33090af")
    return stack.enter_context(c)


def attach(stack,s,args,arm):
    people={}
    if arm!="B":
        for who in (["Menu"] if arm=="C" else ["ChrononTest","ChrononTwo"] if arm=="M" else ["ChrononTest"]):
            people[who]=launch(stack,s.home,args,s.port,who)
    if arm=="C":
        time.sleep(17)
        check(people["Menu"].window() is not None,"no desktop client")
    elif arm!="B":
        for name in people:
            s.wait(name+" joined the game",timeout=120)
        if arm=="F": s.sync("tp ChrononTest 512.5 -60 3.5 0 39")
        else: s.sync("tp ChrononTest 12.5 -60 3.5 0 39")
        if arm=="M": s.sync("tp ChrononTwo 10.5 -60 3.5 0 39")
        time.sleep(3)
        n.issue(s,people["ChrononTest"],"port 0","#0 @ 1,1,1")
        if arm=="A":
            s.sync("setblock 12 -61 5 minecraft:polished_andesite","setblock 12 -60 5 minecraft:air",
                   "give ChrononTest minecraft:lever 1")
    return people


def operate(s,c):
    # One survival placement, then a sustained stream of real right clicks.
    # Check after every click, without retrying a failed action.
    for i in range(31):
        c.click()
        time.sleep(.62)
        value="true" if i%2 else "false"
        key=f"LEVER_{i}_{value}"
        result=s.sync(f"execute if block 12 -60 5 minecraft:lever[powered={value}] run say {key}")
        check("[Server] "+key in result,"missed click "+key)


def sample(home,out,j,port,args):
    arm=j[-1]
    with g.Server(home,port,"trial","-Dscope=true","-Xlog:gc:file=trial-gc.log:uptimenanos,tags") as s:
        with ExitStack() as stack:
            people=attach(stack,s,args,arm)
            s.wait("SCOPE phase 640",timeout=90)
            s.sync("fill 1 2 1 13 159 29 minecraft:air replace minecraft:redstone_block")
            if arm=="A":
                time.sleep(6.7)
                operate(s,people["ChrononTest"])
            s.wait("LIVE measured 768",timeout=130)
            for c in people.values(): check(not c.exited(),"client stopped")
            s.sync("chronon","save-all flush")
        for who in people:
            if who!="Menu": s.wait(who+" left the game")
    for who,c in people.items():
        log=(home/who/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        filtered=re.findall(r"(?:Setting user: \w+|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] #0 [^\r\n]+|Stopping!)",log)
        (out/(j+"-"+who+".txt")).write_text("\n".join(filtered)+"\n",encoding="ascii",newline="\n")
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |measured |reply )|SCOPE (?:hook|phase)|"
                     r"Chronon(?:Test|Two) (?:joined|left) the game|\[Server\] LEVER_|"
                     r"Teleported Chronon\w+ to |All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"factory.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)
    region=nbt.region((home/"world/region/r.0.0.mca").read_bytes())
    (out/(j+"-south.bin")).write_bytes(region[32])
    return {who:c.info for who,c in people.items()}


def run(out,args,port,cache,jobs):
    cache=cache.resolve()
    seed=cache/"seed"
    state=cache/"trial.json"
    if not state.exists():
        cache.mkdir(parents=True,exist_ok=False)
        server=install(seed)
        subprocess.run(n.invoke(seed,"--prepare"),check=True)
        g.plant(seed,1024,port)
        info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                  os=platform.platform(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
                  snapshot=lab.manifest(seed/"world"),port=port,clients={})
        state.write_text(json.dumps(info,indent=2),encoding="utf8")
    info=json.loads(state.read_text(encoding="utf8"))
    check(sources()==info["sources"] and info["port"]==port and info["jobs"]==JOBS,"different trial")
    out.mkdir(parents=True,exist_ok=True)
    for j in jobs:
        check(j in JOBS,"job")
        if j in info["clients"]:
            check(all(lab.digest(out/k)==v for k,v in info["files"].items()),"earlier recording")
            continue
        print("Starting",j,flush=True)
        with tempfile.TemporaryDirectory(dir=cache) as folder:
            home=Path(folder)/"world207"
            shutil.copytree(seed,home)
            check(lab.manifest(home/"world")==info["snapshot"],"snapshot")
            try:
                info["clients"][j]=sample(home,out,j,port,args)
            except BaseException:
                for path in home.glob("trial.log"):
                    print(path.read_text(encoding="utf8",errors="replace")[-2000:])
                raise
        info["files"]=lab.manifest(out)
        state.write_text(json.dumps(info,indent=2),encoding="utf8")
        import visible207_report as report
        report.one(out,j)
    if len(info["clients"])==len(JOBS):
        (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","cache","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25590)
    p.add_argument("--jobs",nargs="*",default=JOBS)
    a=p.parse_args()
    run(a.output,(a.minecraft,a.client,a.version),a.port,a.cache,a.jobs)
