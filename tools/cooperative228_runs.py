"""Replay #222 and then contend for two last items from a loaded and a toggled factory."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import time
from unittest.mock import patch

import loader_cooperative as build
from loader_cooperative import lab,check
import factory222_runs as ten
from factory222_runs import prior,qa,mark,wait,poll,invoke,nbt

EXP=lab.ROOT/"experiments/228"
OFF="setblock 7 -59 4 minecraft:redstone_block"
ON="setblock 7 -59 4 minecraft:lever[face=floor,powered=false]"
AWAY="forceload add 160000 0 160015 15"
DROP="forceload remove 160000 0 160015 15"
REMOTE="160007 -60 7"
FIRST='if data block 8 -60 2 Items[{id:"minecraft:stone_bricks",count:1}]'
SECOND='if data block 24 -60 7 Items[{id:"minecraft:deepslate_bricks",count:4}]'
ARMS={"legacy":"-Dchronon.traceSignalLoad=true","peek":"-Dchronon.traceSignalLoad=false",
      "normal":"-Dchronon.trace=false"}


def observer(files,root):
    # The QA tracer calls Level.getBlockEntity every tick. Even after a successful
    # isLoaded check that call can request a full chunk again. Change only the
    # optional comparator sampler, not the simulation, panel or inspect commands.
    return build.modified(files,root,{
        "Engine.java":[("int signal=game.signal(ports[i]);","int signal=game.peekSignal(ports[i]);")],
        "Adapter.java":[("    int signal(Port p) {","""    private final boolean oldTrace=Boolean.getBoolean("chronon.traceSignalLoad");
    private Object cache;
    private Method xPos,zPos,chunkNow,entities;
    int peekSignal(Port p) {
        if(oldTrace) return signal(p);
        if(cache==null) {
            try {
                cache=call(level.getClass().getMethod("l"),level);
                xPos=p.signal.getClass().getMethod("u");
                zPos=p.signal.getClass().getMethod("w");
                chunkNow=cache.getClass().getMethod("a",int.class,int.class);
                entities=Class.forName("dvi").getMethod("G");
            } catch(ReflectiveOperationException e) { throw new IllegalStateException(e); }
        }
        int x=(int)call(xPos,p.signal),z=(int)call(zPos,p.signal);
        var c=call(chunkNow,cache,x>>4,z>>4);
        if(c==null) return -1;
        var e=((java.util.Map<?,?>)call(entities,c)).get(p.signal);
        return comparator.isInstance(e)?(int)call(signal,e):-1;
    }
    int signal(Port p) {""")]})


def sources():
    return build.sources()|ten.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                         for p in (Path(__file__),Path(ten.__file__))}


def expect(s,p,req,*fields):
    """Read-only retries until the completed wave has been seen. Keep every reply."""
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        text=s.sync(f"chronon inspect {p} {req}")
        found=re.findall(rf"LIVE reply inspect={p} req={req} [^\r\n]*",text)
        check(len(found)==1,"inspect reply "+str(req))
        if set(fields)<=set(found[0].split()):
            return
        time.sleep(.16)
    raise RuntimeError(str(fields)+" missing in "+found[0])


def save(s,out,stage):
    ten.save(s,out,stage)
    region=nbt.region((s.home/"world/region/r.312.0.mca").read_bytes())
    (out/f"{stage}-remote.bin").write_bytes(region[16])
    lines=re.findall(r"LIVE activity=[^\r\n]+",s.read())
    (out/f"{stage}-hooks.txt").write_text("".join(s+"\n" for s in lines),encoding="ascii",newline="\n")


def contest(home,out,port):
    with prior.Live(home,port,"contest") as s:
        # A port far beyond all other tickets should go fully offline after they expire.
        expect(s,6,1,"state=UNBOUND")
        s.sync(AWAY)
        poll(s,"if loaded "+REMOTE,"AWAKE")
        wait(s,"bound=6 at=160007,-60,7 line=6",
             "setblock 160006 -60 7 minecraft:barrel[facing=up]",
             "setblock "+REMOTE+" minecraft:gold_block",
             "setblock 160008 -60 7 minecraft:barrel[facing=up]",
             "chronon bind 6 "+REMOTE)
        expect(s,6,2,"state=OPEN","loaded=1")
        s.sync(DROP)
        expect(s,6,3,"state=CHUNK","loaded=0")
        mark(s,"STILL_ASLEEP","unless loaded "+REMOTE)
        # Do not infer a transport failure from a lack of output.
        s.sync(ten.BREAK,"chronon route 4 5")
        expect(s,4,4,"state=CUT","line=5")
        s.sync(ten.JOIN,"setblock 40 -60 7 air")
        expect(s,5,5,"state=BARREL")
        expect(s,4,6,"state=TARGET")
        s.sync("setblock 40 -60 7 minecraft:barrel[facing=up]","chronon route 4 4")
        expect(s,4,7,"state=OPEN","line=4")
        # Both extraction ports are open before one new stone brick is produced.
        s.sync("chronon mode 2 out","chronon mode 4 out",
               "chronon collect 2 0 5 7 stone","chronon collect 4 0 5 7 stone",
               "chronon split 0 0 5 7 3","chronon recipe 0 pause",
               "item replace block 6 -60 4 container.0 with minecraft:cobblestone 1")
        expect(s,0,8,"stage=PAUSE")
        s.sync("chronon recipe 0 slate")
        expect(s,0,9,"stage=FILTER")
        s.sync("chronon recipe 0 stone")
        expect(s,0,10,"stage=ENERGY")
        s.sync(OFF,"item replace block 6 -60 4 container.0 with minecraft:coal 1")
        expect(s,0,11,"state=POWER","stage=OFFLINE","in=-1","out=-1")
        mark(s,"CANCELLED","if items block 6 -60 4 container.0 minecraft:coal")
        s.sync(ON)
        poll(s,FIRST,"WINNER")
        mark(s,"UNCHANGED",'if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:4}]')
        # Preserve the first stone, occupy everything else. Port 2 must fail on
        # slate without losing the right of port 4 to try in the same wave.
        s.sync(OFF,ten.LOCK,"chronon collect 2 0 5 7 slate","chronon collect 4 0 5 7 slate",
               "chronon recipe 0 slate",
               *(f"item replace block 8 -60 2 container.{i} with minecraft:dirt 1" for i in range(1,27)),
               "item replace block 6 -60 4 container.0 with minecraft:coal 1",
               "item replace block 6 -60 4 container.1 with minecraft:cobbled_deepslate 1")
        expect(s,4,12,"state=POWER")
        s.sync(ON)
        expect(s,2,13,"state=OPEN","out=-3")
        wait(s,"bank=0 slot=7 stone,slate,cap=0,1,3","chronon stock 0 7")
        s.sync(ten.UNLOCK)
        poll(s,SECOND,"FALLTHROUGH")
        mark(s,"NO_COPY",FIRST+" unless items block 8 -60 2 container.* minecraft:deepslate_bricks")
        s.sync("setblock 39 -60 7 air")
        expect(s,5,14,"state=CORE")
        s.sync("setblock 39 -60 7 minecraft:gold_block")
        expect(s,5,15,"state=OPEN")
        # Duplicate and out-of-order reads must cause no transfer.
        s.sync("chronon inspect 2 21","chronon inspect 4 19","chronon inspect 2 21",
               "chronon stock 0 7","chronon stock 5 7","chronon","save-all flush")
    save(s,out,"contest")


def cold(home,out,port,stage="cold"):
    with prior.Live(home,port,stage) as s:
        if stage=="cold": expect(s,6,1,"state=CHUNK","loaded=0")
        mark(s,"NOT_RELOADED","unless loaded "+REMOTE)
        s.sync(AWAY)
        if stage=="cold": expect(s,6,2,"state=OPEN","loaded=1")
        else: wait(s,",6,6,0,0,0,0,0,0,0,0,0,0,0,OPEN")
        mark(s,"REMEMBERED","if block "+REMOTE+" minecraft:gold_block")
        s.sync(DROP)
        if stage=="cold": expect(s,6,3,"state=CHUNK","loaded=0")
        else: wait(s,",6,6,0,-2,-2,0,0,0,0,0,0,0,0,CHUNK")
        mark(s,"FINAL",FIRST+" "+SECOND+
             ' if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:4}]')
        s.sync("chronon grid 0","chronon dispatch 2","chronon dispatch 4","chronon stock 0 7",
               "chronon","save-all flush")
    save(s,out,stage)


def paired(home,out,port):
    """Hold prior stock and the remote port fixed. Only the optional QA observation differs."""
    for arm,flag in ARMS.items():
        print("Remote ticket control",arm,flush=True)
        target=home.parent/("ticket-"+arm)
        subprocess.run(invoke(home,"--recover",target),check=True,stdout=subprocess.DEVNULL)
        rt=qa.runtime(target)
        check(rt.inventory(rt.checked(target,True))==rt.inventory(rt.checked(home,False)),"paired checkpoint")
        # _JAVA_OPTIONS overrides the existing QA harness's JAVA_TOOL_OPTIONS.
        with patch.dict(os.environ,_JAVA_OPTIONS=flag),prior.Live(target,port,arm) as s:
            expect(s,6,1,"state=CHUNK","loaded=0")
            s.sync(AWAY)
            expect(s,6,2,"state=OPEN","loaded=1")
            text=s.sync(DROP,"chronon inspect 6 3")
            def tick(text):
                return int(re.search(r"LIVE reply inspect=6 req=3 rev=\d+ tick=(\d+)",text)[1])
            start=tick(text)
            while tick(text)-start<64:
                time.sleep(.11)
                text=s.sync("chronon inspect 6 3")
            # This command checks a stronger condition than Level.isLoaded.
            mark(s,"AFTER_64","unless loaded "+REMOTE)
        rows=re.findall(r"(?:LIVE (?:ready |reply |signal=|move=\d+,6,)|\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",s.read())
        (out/f"ticket-{arm}.txt").write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")


def run(out,root,port):
    check(not root.exists() and not out.exists(),"choose unused directories")
    root.mkdir(parents=True)
    out.mkdir(parents=True)
    with patch.object(prior,"ORDER",ten.ORDER):
        home=root/"new"
        lock=build.install(home,extra=observer)
        subprocess.run(invoke(home,"--prepare","--port",str(port)),check=True)
        print("Replaying #222",flush=True)
        ten.produce(home,out,port)
        ten.recover(home,out,port)
        print("Contending and unloading",flush=True)
        contest(root/"restored",out,port)
        print("Cold check",flush=True)
        cold(root/"restored",out,port)
        print("Disable diagnostics and recheck",flush=True)
        with patch.dict(os.environ,JDK_JAVA_OPTIONS="-Dchronon.noInspect=true"):
            cold(root/"restored",out,port,"disabled")
    controls(out,root,port,lock)


def controls(out,root,port,lock):
    with patch.object(prior,"ORDER",ten.ORDER):
        paired(root/"restored",out,port)
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
        server=lock,sources=sources(),port=port,trace=True,no_inspect=["disabled"],arms=ARMS,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("--port",type=int,default=25728)
    args=parser.parse_args()
    run(args.output.resolve(),args.work.resolve(),args.port)
