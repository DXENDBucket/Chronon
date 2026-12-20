"""Demo 12 on a loopback-only dedicated server. Keep the same snapshot for all observers."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time
from unittest.mock import patch

import loader_remote as build
import cooperative228_runs as eleven
from cooperative228_runs import ten,prior,qa,mark,wait,poll,invoke,nbt
from loader_remote import lab,check

EXP=lab.ROOT/"experiments/237"
WEST="forceload add -16 -16 47 31"
EAST="forceload add 512 0 543 15"
DROP="forceload remove all"
SL="99999999"
CUT="setblock 528 -61 7 air"
JOIN="setblock 528 -61 7 minecraft:waxed_copper_block"
ELOCK="setblock 535 -59 7 minecraft:redstone_block"
OPEN="setblock 535 -59 7 air"
REMOTE="535 -60 7"
THERE="if loaded 535 -60 7 if loaded 519 -60 7"
FIRST='if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:1}]'
SLATE='if data block 536 -60 7 Items[{id:"minecraft:deepslate_bricks",count:1}]'
STONE='if data block 536 -60 7 Items[{id:"minecraft:stone_bricks",count:1}]'
ARMS=("disabled","idle","burst")
TRACE=r"(?:LIVE (?:module=|activity=|tickHook=|reply |burn=|motor=|power=|move=|depot=|pipes=|ready |signal=|dispatch=|relay=|unloaded=|handler=)|\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*"
PROBE=Path(__file__).with_name("Watcher237.java")


def sources():
    return build.sources()|eleven.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (PROBE,Path(__file__))}


def observer(root):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.base.EXPORT,
                        "-d",tmp,PROBE],check=True)
        build.base.jar(root/"witness.jar",Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.probe.Watcher237\r\n\r\n"})


def fork(home,target):
    subprocess.run(invoke(home,"--recover",target),check=True,stdout=subprocess.DEVNULL)
    rt=qa.runtime(target)
    check(rt.inventory(rt.checked(target,True))==rt.inventory(rt.checked(home,False)),"checkpoint identity")


def save(s,out,stage):
    qa.runtime(s.home).checked(s.home,True)
    ten.build.power.legacy.shared.snapshot(s.home/"world",out,stage)
    for x in (1,32,33):
        region=nbt.region((s.home/f"world/region/r.{x//32}.0.mca").read_bytes())
        (out/f"{stage}-{x}.bin").write_bytes(region[x%32])
    (out/f"{stage}.txt").write_text("\n".join(re.findall(TRACE,s.read()))+"\n",encoding="ascii",newline="\n")


def watch(s,p,req,*fields):
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        text=s.sync(f"chronon observe {p} {req}")
        row,=re.findall(rf"LIVE reply observe={p} req={req} [^\r\n]*",text)
        if set(fields)<=set(row.split()): return
        time.sleep(.12)
    raise RuntimeError("missing "+str(fields)+" in "+row)


def detached(s,keys):
    deadline=time.monotonic()+25
    while time.monotonic()<deadline:
        log=s.read()
        check("Failed to save chunk" not in log and "NoSuchMethodError" not in log,"unload failure")
        observed=set(map(int,re.findall(r"LIVE unloaded=\d+,(\d+)",log)))
        if keys<=observed: return
        time.sleep(.1)
    raise RuntimeError(f"still waiting for physical unload {keys-observed}")


def prepare(home,out,port):
    with prior.Live(home,port,"hold") as s:
        watch(s,0,1,"now=OFFLINE")
        watch(s,6,2,"now=UNBOUND")
        s.sync(WEST,EAST)
        poll(s,THERE+" if loaded 7 -60 4 if loaded 23 -60 7","READY")
        wait(s,"bound=6 at=535,-60,7 line=6","chronon bind 5 519 -60 7","chronon bind 6 535 -60 7")
        # Keep the relay address unreachable via alternative single-bank rules and remapped lines.
        wait(s,"rejected=6 reason=RELAY",f"chronon ship 6 0 {SL} all")
        wait(s,"rejected=6 reason=RELAY",f"chronon collect 6 4 0 {SL} stone")
        wait(s,"rejected=2 reason=RELAY",f"chronon collect 2 0 4 {SL} stone")
        s.sync(f"chronon split 0 0 4 {SL} 1","chronon mode 4 out","chronon mode 6 out",
               f"chronon collect 4 0 4 {SL} stone",f"chronon collect 6 0 4 {SL} stone")
        wait(s,"rejected=6 reason=RELAY","chronon route 6 0")
        watch(s,6,3,"now=LIVE","state=OPEN","fresh=KNOWN")
        s.sync("item replace block 6 -60 4 container.0 with minecraft:coal",
               "item replace block 6 -60 4 container.1 with minecraft:cobblestone")
        poll(s,FIRST+" unless items block 536 -60 7 container.* *","FIRST_WIN")
        watch(s,6,4,"stock=0,0","winner=4","bank=0","item=1")
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:dirt",count:1}' for i in range(27))
        s.sync(ELOCK,"chronon direct 4",f"chronon collect 6 0 4 {SL} slate",
               "setblock 536 -60 7 air","setblock 536 -60 7 minecraft:barrel[facing=up]{Items:["+slots+"]}",
               "item replace block 6 -60 4 container.0 with minecraft:coal 2",
               "item replace block 6 -60 4 container.1 with minecraft:cobblestone",
               "item replace block 6 -60 4 container.2 with minecraft:cobbled_deepslate")
        watch(s,6,5,"stock=1,1","state=POWER","winner=4")
        s.sync(OPEN)
        watch(s,6,6,"stock=1,1","state=OPEN","out=-3")
        s.sync(CUT)
        watch(s,6,7,"state=CUT","stock=1,1")
        s.sync("item replace block 536 -60 7 container.0 with air","setblock 519 -60 7 air",JOIN)
        watch(s,6,8,"state=TARGET","stock=1,1")
        s.sync(CUT,"setblock 519 -60 7 minecraft:gold_block")
        watch(s,6,9,"state=CUT","stock=1,1")
        mark(s,"UNCHANGED",FIRST+" unless items block 536 -60 7 container.0 *")
        s.sync(DROP)
        watch(s,6,10,"state=CHUNK","now=OFFLINE","stock=1,1")
        watch(s,0,11,"state=CHUNK","now=OFFLINE","stock=1,1")
        detached(s,{0,1,32,33})
        mark(s,"ASLEEP","unless loaded 7 -60 4 unless loaded "+REMOTE)
        s.sync("save-all flush")
    save(s,out,"hold")


def exercise(home,out,port,arm):
    flags={"JDK_JAVA_OPTIONS":os.environ["JDK_JAVA_OPTIONS"]+" -Dchronon.noInspect=true"} if arm=="disabled" else {}
    with patch.dict(os.environ,**flags),prior.Live(home,port,arm) as s:
        def repeat(n):
            # Two independent request streams address the two factories. Include
            # the same local dispatch preview used by the K panel on every pair.
            for i in range(5):
                req=n*10+i+1
                if arm=="burst":
                    s.sync(f"chronon observe 0 {req}",f"chronon observe 6 {1000+req}","chronon dispatch 6")
                else:
                    s.sync()
        wait(s,",6,6,0,-2,-2,0,0,0,0,0,0,0,0,CHUNK")
        repeat(0)
        mark(s,"COLD","unless loaded 7 -60 4 unless loaded "+REMOTE)
        s.sync(EAST)
        wait(s,",6,6,0,-2,-2,0,0,0,0,0,0,0,0,CUT")
        repeat(1)
        mark(s,"BROKEN",THERE+" unless loaded 7 -60 4 unless items block 536 -60 7 container.0 *")
        s.sync(JOIN)
        poll(s,SLATE+" unless items block 536 -60 7 container.* minecraft:stone_bricks","FILTER")
        repeat(2)
        s.sync("item replace block 536 -60 7 container.1 with air",f"chronon collect 6 0 4 {SL} stone")
        poll(s,SLATE+" "+STONE+" unless loaded 7 -60 4","PAID")
        repeat(3)
        s.sync("forceload remove 512 0 543 15")
        repeat(4)
        wait(s,",6,6,0,-2,-2,0,0,0,0,0,0,0,0,CHUNK")
        detached(s,{32,33})
        repeat(5)
        mark(s,"RETURN","unless loaded 7 -60 4 unless loaded "+REMOTE)
        s.sync("save-all flush")
    save(s,out,arm)


def cold(home,out,port):
    with prior.Live(home,port,"confirm") as s:
        watch(s,6,1,"now=OFFLINE","winner=6","stock=0,0","item=1","bank=0")
        s.sync(WEST,EAST)
        poll(s,THERE+" if loaded 23 -60 7","REOPEN")
        watch(s,6,2,"state=OPEN","winner=6","stock=0,0","now=LIVE")
        mark(s,"ONCE",FIRST+" "+SLATE+" "+STONE)
        s.sync(DROP,"chronon observe 6 9","chronon observe 0 3","chronon observe 6 9")
        watch(s,6,4,"state=CHUNK","now=OFFLINE","winner=6")
        detached(s,{0,1,32,33})
        s.sync("save-all flush")
    save(s,out,"confirm")


def run(out,root,port):
    check(not root.exists() and not out.exists(),"choose unused directories")
    root.mkdir(parents=True)
    out.mkdir(parents=True)
    original=root/"new"
    lock=build.install(original)
    subprocess.run(invoke(original,"--prepare","--port",str(port)),check=True)
    check("Unmarked all force loaded chunks" in (original/"prepare.log").read_text(encoding="utf8"),"no seed tickets")
    site=root/"relay"
    fork(original,site)
    observer(root)
    with patch.object(prior,"ORDER",ten.ORDER),patch.dict(os.environ,JDK_JAVA_OPTIONS="-javaagent:../witness.jar"):
        print("Competing and staging two items",flush=True)
        prepare(site,out,port)
    replay(out,root,port,lock)


def replay(out,root,port,lock):
    original=root/"new"
    site=root/"relay"
    with patch.object(prior,"ORDER",ten.ORDER),patch.dict(os.environ,JDK_JAVA_OPTIONS="-javaagent:../witness.jar"):
        for arm in ARMS:
            print("Replaying control",arm,flush=True)
            target=root/("arm-"+arm)
            fork(site,target)
            exercise(target,out,port,arm)
        cold(root/"arm-burst",out,port)
    with patch.object(prior,"ORDER",ten.ORDER):
        print("Replaying #222 and #228",flush=True)
        ten.produce(original,out,port)
        ten.recover(original,out,port)
        eleven.contest(root/"restored",out,port)
        eleven.cold(root/"restored",out,port)
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
        server=lock,sources=sources(),port=port,trace=True,no_inspect=["disabled"],
        witness=lab.digest(root/"witness.jar"),files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("--port",type=int,default=25737)
    args=parser.parse_args()
    run(args.output.resolve(),args.work.resolve(),args.port)
