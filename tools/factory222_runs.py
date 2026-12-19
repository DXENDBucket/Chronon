"""Exercise a third chunk, dynamic routing, blocked transfers, recovery and another cold start."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time
from unittest.mock import patch

import loader_factory as build
import power216_runs as prior
from industrial188_runs import qa,invoke,mark
from loader_factory import lab,check
from line48_report import nbt

ORDER=[*prior.ORDER,"splitter","collector"]
LOCK="setblock 23 -59 7 minecraft:redstone_block"
UNLOCK="setblock 23 -59 7 minecraft:lever[face=floor,powered=false]"
BREAK="setblock 32 -61 7 minecraft:air"
JOIN="setblock 32 -61 7 minecraft:waxed_copper_block"
FULL=",4,0,5,7,0,2,-1,2,5,-3,3,0,3,1,2,3"
MISSING=",4,0,5,7,0,2,-1,-1,-1,0,3,0,3,1,2,3"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
        (Path(__file__),Path(prior.__file__),Path(qa.__file__),Path(__file__).with_name("industrial188_runs.py"),
         Path(__file__).with_name("outlet177_runs.py"),Path(nbt.__file__))}


def save(s,out,stage):
    qa.runtime(s.home).checked(s.home,True)
    build.power.legacy.shared.snapshot(s.home/"world",out,stage)
    region=nbt.region((s.home/"world/region/r.0.0.mca").read_bytes())
    for i in (1,2):
        (out/f"{stage}-{i}.bin").write_bytes(region[i])
    rows=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |burn=|motor=|power=|move=|depot=|pipes=|ready |signal=|dispatch=)|"
                    r"\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",s.read())
    (out/(stage+".txt")).write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")


def wait(s,marker,*commands):
    pos=len(s.read())
    if commands: s.sync(*commands)
    s.wait(marker,start=pos,timeout=18)


def poll(s,condition,label):
    until=time.monotonic()+18
    while time.monotonic()<until:
        if "[Server] VERIFIED_"+label in s.sync(f"execute {condition} run say VERIFIED_{label}"):
            return
        time.sleep(.2)
    raise RuntimeError(label)


def produce(home,out,port):
    with prior.Live(home,port,"produce") as s:
        s.sync("forceload add -16 -16 47 31")
        poll(s,"if loaded 39 -60 7","THIRD")
        wait(s,"rejected=5 reason=CHUNK","chronon bind 5 160000 -60 7")
        mark(s,"NO_LOAD","unless loaded 160000 -60 7")
        s.sync("setblock 23 -60 11 minecraft:air")
        poll(s,"if block 23 -60 11 minecraft:cobblestone","RENEWED")
        wait(s,"bound=5 at=39,-60,7 line=5","fill 24 -61 7 39 -61 7 minecraft:waxed_copper_block",
             "setblock 38 -60 7 minecraft:barrel[facing=up]","setblock 39 -60 7 minecraft:gold_block",
             "setblock 40 -60 7 minecraft:barrel[facing=up]","chronon bind 5 39 -60 7")
        wait(s,"dispatch=0 split 0 5 7 3 a=0,0,0 b=0,0,0 next=0","chronon split 0 0 5 7 3")
        wait(s,"rejected=0 reason=SAME_BANK","chronon split 0 0 0 7 3")
        wait(s,",0,0,0,-1,-1,0,0,0,0,0,0,0,",BREAK,"setblock 7 -59 4 minecraft:redstone_block",
             "item replace block 6 -60 4 container.0 with minecraft:coal 7",
             "item replace block 6 -60 4 container.1 with minecraft:cobblestone 4",
             "item replace block 6 -60 4 container.2 with minecraft:cobbled_deepslate 3",
             "item replace block 6 -60 4 container.3 with minecraft:coal[minecraft:custom_data={keep:222}]")
        mark(s,"VETO",'if data block 6 -60 4 Items[{id:"minecraft:coal",count:7}] unless items block 8 -60 4 container.* *')
        wait(s,",0,0,4,-3,0,0,0,0,0,0,1,3,","setblock 7 -59 4 minecraft:lever[face=floor,powered=false]")
        wait(s,"dispatch=0 split 0 5 7 3 a=3,0,3 b=0,0,0 next=-1","chronon dispatch 0")
        wait(s,",0,0,1,-3,0,0,0,0,0,0,0,1,",JOIN)
        wait(s,"dispatch=0 split 0 5 7 3 a=3,0,3 b=1,2,3 next=-1","chronon dispatch 0")
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:dirt",count:1}' for i in range(27))
        wait(s,",4,4,0,-1,-1,0,0,0,0,0,0,0,",LOCK,"setblock 24 -60 7 air",
             "setblock 24 -60 7 minecraft:barrel[facing=up]{Items:["+slots+"]}",
             "chronon mode 4 out","chronon collect 4 0 5 7 slate")
        wait(s,FULL,UNLOCK)
        wait(s,MISSING,BREAK)
        mark(s,"DISCONNECTED","if block 32 -61 7 air unless items block 24 -60 7 container.* minecraft:deepslate_bricks")
        wait(s,FULL,JOIN)
        wait(s,MISSING,"setblock 40 -60 7 air")
        mark(s,"DAMAGED","if block 40 -60 7 air if block 32 -61 7 minecraft:waxed_copper_block")
        wait(s,FULL,"setblock 40 -60 7 minecraft:barrel[facing=up]")
        s.sync("chronon dispatch 4","chronon","save-all flush")
    save(s,out,"produce")


def recover(home,out,port):
    target=home.parent/"restored"
    subprocess.run(invoke(home,"--recover",target),check=True,stdout=subprocess.DEVNULL)
    rt=qa.runtime(target)
    check(rt.inventory(rt.checked(target,True))==rt.inventory(rt.checked(home,False)),"whole checkpoint")
    with prior.Live(target,port,"resume","--scan") as s:
        wait(s,FULL)
        wait(s,",4,4,0,-1,-1,0,0,0,0,0,0,0,",LOCK,"item replace block 24 -60 7 container.0 with minecraft:air")
        mark(s,"CANCELLED","unless items block 24 -60 7 container.0 *")
        wait(s,",4,0,5,7,0,2,-1,-1,-1,0,3,0,3,1,0,3",UNLOCK)
        mark(s,"FILTER",'if data block 24 -60 7 Items[{id:"minecraft:deepslate_bricks",count:3}] '
             "unless items block 24 -60 7 container.* minecraft:stone_bricks")
        wait(s,",4,5,0,7,0,1,-1,-1,-1,0,0,0,0,0,0,0","item replace block 24 -60 7 container.1 with minecraft:air",
             "chronon collect 4 5 0 7 stone")
        mark(s,"DELIVERED",'if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:4}]')
        s.sync("chronon dispatch 4","chronon","save-all flush")
    save(s,out,"resume")
    with prior.Live(target,port,"restart") as s:
        wait(s,",4,5,0,7,0,1,-1,-1,-1,0,0,0,0,0,0,0")
        time.sleep(.9)
        mark(s,"ONCE",'if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:4}] '
             'if data block 24 -60 7 Items[{id:"minecraft:deepslate_bricks",count:3}]')
        wait(s,"dispatch=4 off","chronon unbind 4","chronon bind 4 23 -60 7","chronon dispatch 4")
        wait(s,"dispatch=0 off","chronon direct 0","chronon dispatch 0")
        s.sync("chronon","save-all flush")
    save(s,out,"restart")


def run(out,port):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp,patch.object(prior,"ORDER",ORDER):
        home=Path(tmp)/"new"
        lock=build.install(home)
        subprocess.run(invoke(home,"--prepare"),check=True)
        try:
            produce(home,out,port)
            recover(home,out,port)
        except Exception:
            for path in home.parent.glob("*/*.log"):
                if path.stem in ("produce","resume","restart"):
                    lines=path.read_text(encoding="utf8",errors="replace").splitlines()
                    print("\n".join(x for x in lines if "ERROR" in x or "Exception" in x or "chronon.live" in x)[-1200:])
                    print("\n".join(x for x in lines if "LIVE reply" in x)[-1000:])
            raise
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
            os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
            bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
            server=lock,sources=sources(),port=port,files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--port",type=int,default=25596)
    args=parser.parse_args()
    run(args.output,args.port)
