"""Survival QA on an isolated desktop. Supply a remote press and reroute when its primary generator locks."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time
from unittest.mock import patch

import buildable194_runs as construction
from industrial188_runs import Live as PressServer,command,mark,qa,client,invoke,VERSION
import loader_power as build
from loader_power import lab,check
from line48_report import nbt

EXP=lab.ROOT/"experiments/216"
ORDER=["kiln","mill","breaker","panel","outlet","cable","warehouse","dynamo","sequencer"]


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                            (Path(__file__),Path(qa.__file__),Path(client.__file__),Path(construction.__file__),
                             Path(construction.prior.__file__),Path(construction.prior.prior.__file__))}


class Live(PressServer):
    def __exit__(self,*exc):
        qa.Server.__exit__(self,True,None,None)
        if exc[0] is None:
            log=self.read()
            check(self.proc.returncode==0 and "All dimensions are saved" in log and
                  not any(s in log for s in ("Failed to save","Failed to store","Exception in thread",
                  "Encountered an unexpected","Unknown or incomplete","<--[HERE]")),"failed server "+str(self.log))
            check(re.findall(r"LIVE module=(\w+) provider=",log)==ORDER and log.count("LIVE tickHook=1")==1,"modules")


def save(s,out,j):
    qa.runtime(s.home).checked(s.home,True)
    build.legacy.shared.snapshot(s.home/"world",out,j)
    region=nbt.region((s.home/"world/region/r.0.0.mca").read_bytes())
    (out/(j+"-east.bin")).write_bytes(region[1])
    raw=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |burn=|motor=|power=|move=|depot=|pipes=|ready |signal=)|ChrononTest (?:joined|left) the game|"
                   r"\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(raw)+"\n",encoding="ascii",newline="\n")


def place(s,c,x,block,label,empty):
    # Mouse clicks in the isolated client can be lost. Retry only against verified air.
    for attempt in range(3):
        try:
            construction.place(s,c,x,block,label,empty)
            return
        except ValueError:
            result=s.sync(f"execute if block {x} -60 5 minecraft:air if items entity ChrononTest "
                          f"hotbar.* minecraft:{block} run say RETRY_{label}")
            if attempt==2 or "[Server] RETRY_"+label not in result: raise


def mine(s,c):
    child=c.window()
    check(child is not None and c.user.PostMessageW(child,0x201,1,0),"start breaking")
    try:
        for _ in range(30):
            result=s.sync("execute if block 16 -60 5 minecraft:air run say VERIFIED_MINED")
            if "[Server] VERIFIED_MINED" in result: break
        else: raise RuntimeError("no block break")
    finally:
        check(c.user.PostMessageW(child,0x202,0,0),"stop breaking")


def issue(s,c,words,reply):
    pos=len(s.read())
    command(c,"/chronon "+words)
    s.wait("LIVE reply "+reply,start=pos,timeout=10)


def play(home,out,mc,jar,version,port):
    with Live(home,port,"play") as s:
        # Harness scaffolding. Leave the critical x=16 connector and the complete
        # east factory empty. The survival client must place and mine them itself.
        s.sync("forceload add -16 -16 31 31")
        with patch.object(client,"VERSION",VERSION),client.Client(home/"player",mc,jar,version,port) as c:
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            s.sync("fill 14 -61 2 22 -61 7 minecraft:polished_andesite",
                   "fill 8 -61 5 14 -61 5 minecraft:waxed_copper_block",
                   "fill 14 -60 5 15 -60 5 minecraft:waxed_copper_block",
                   "setblock 17 -60 5 minecraft:waxed_copper_block",
                   "fill 17 -61 5 19 -61 5 minecraft:waxed_copper_block")
            issue(s,c,"store 0 0 99999999 1","outlet=0 store 0 99999999 1")
            issue(s,c,"store 3 0 99999999 1","outlet=3 store 0 99999999 1")
            issue(s,c,"recipe 0 slate","grid=0 recipe=slate")
            issue(s,c,"supply 0 4 4","grid=0 recipe=slate charge=0/16 supply=4(0)/4(0)")
            issue(s,c,"supply 3 4 3","grid=3 recipe=auto charge=0/16 supply=4(0)/3(0)")
            print("Player selected ore inlet",flush=True)
            mark(s,"UNLOADED","unless loaded 160000 -60 0")
            s.sync("chronon bind 5 160000 -60 0")
            s.wait("LIVE reply rejected=5 reason=CHUNK",timeout=5)
            mark(s,"STILL_UNLOADED","unless loaded 160000 -60 0")
            s.sync("setblock 6 -59 4 minecraft:hopper[facing=down]",
                   'setblock 7 -61 7 minecraft:dropper[facing=up]{Items:[{Slot:0b,id:"minecraft:cobblestone",count:1}]}',
                   "tp ChrononTest 7.5 -60 7.5 180 68","setblock 7 -61 8 minecraft:redstone_block")
            time.sleep(1.6)
            mark(s,"RAW","if items entity ChrononTest hotbar.0 minecraft:cobblestone")
            s.sync("setblock 6 -59 5 minecraft:polished_andesite","tp ChrononTest 6.5 -58 5.1 180 68")
            time.sleep(.68)
            c.key(0x51)
            s.wait(",0,0,0,0,1,0,1,0,0,0,0,0,",timeout=6)
            mark(s,"PAID","unless items entity ChrononTest hotbar.* * unless items block 6 -60 4 container.* *")
            s.sync("fill 7 -61 7 7 -61 8 minecraft:waxed_copper_block","give ChrononTest minecraft:barrel 2")
            place(s,c,18,"barrel","INPUT",False)
            place(s,c,20,"barrel","OUTPUT",True)
            s.sync("chronon bind 4 19 -60 5","give ChrononTest minecraft:gold_block")
            s.wait("LIVE reply rejected=4 reason=CORE",timeout=5)
            place(s,c,19,"gold_block","CORE",True)
            issue(s,c,"bind 4 19 -60 5","bound=4 at=19,-60,5 line=4")
            issue(s,c,"route 4 0","port=4 line=0 ")
            issue(s,c,"ship 4 0 99999999 stone","outlet=4 ship 0 99999999 stone")
            issue(s,c,"mode 4 in","mode=4 in")
            s.sync("chronon bind 5 20 -60 5","item replace block 18 -60 5 container.0 with minecraft:charcoal 2")
            s.wait("LIVE reply rejected=5 reason=CONFLICT",timeout=5)
            s.wait(",4,0,1,-2,-2,0,1,0,0,0,0,0,0,CUT",timeout=6)
            mark(s,"CUT","if items block 18 -60 5 container.0 minecraft:charcoal if block 16 -60 5 minecraft:air")
            # The eastern generator can work locally before any western machine can reach its charge.
            pos=len(s.read())
            issue(s,c,"route 4 4","port=4 line=4 ")
            s.wait(",4,0,8",start=pos,timeout=6)
            issue(s,c,"grid 4","grid=4 recipe=auto charge=8/16")
            issue(s,c,"recipe 0 stone","grid=0 recipe=stone charge=0/16 supply=4(8)/4(8)")
            issue(s,c,"route 4 0","port=4 line=0 ")
            s.wait(",4,0,1,-2,-2,0,1,0,0,0,0,0,0,CUT",start=len(s.read()),timeout=6)
            s.sync("give ChrononTest minecraft:waxed_copper_block")
            place(s,c,16,"waxed_copper_block","JOIN",True)
            s.wait(",0,0,99999999,1,0,1,0,1,1,1,0,0,0",timeout=7)
            issue(s,c,"grid 4","grid=4 recipe=auto charge=4/16")
            s.sync("setblock 19 -59 5 minecraft:redstone_block","give ChrononTest minecraft:iron_pickaxe")
            issue(s,c,"mode 4 out","mode=4 out")
            s.wait(",4,0,0,-1,-1,0,0,0,0,0,0,0,",timeout=7)
            s.sync("item replace block 6 -60 12 container.0 with minecraft:cobbled_deepslate 1",
                   "item replace block 6 -60 12 container.1 with minecraft:coal 1",
                   "item replace block 6 -60 12 container.2 with minecraft:coal[minecraft:custom_data={keep:216}]")
            s.wait(",3,3,1,-3,0,0,0,0,0,0,0,1,",timeout=7)
            issue(s,c,"stock 0 99999999","bank=0 slot=99999999 stone,slate,cap=1,0,1")
            mark(s,"SATURATED","unless items block 8 -60 12 container.* * unless items block 8 -60 4 container.* *")
            mark(s,"LOCKED","if items entity ChrononTest hotbar.0 minecraft:iron_pickaxe "
                 "unless items block 20 -60 5 container.* * unless items block 18 -60 5 container.* *")
            mine(s,c)
            s.sync("setblock 19 -59 5 air","tp ChrononTest 16.5 -60 5.5 0 39")
            s.wait(",4,0,0,-2,-2,0,0,0,0,0,0,0,0,CUT",timeout=7)
            time.sleep(1.45)
            mark(s,"RECLAIMED","if items entity ChrononTest hotbar.1 minecraft:waxed_copper_block "
                 "unless items block 20 -60 5 container.* *")
            s.sync("setblock 20 -61 5 minecraft:hopper[facing=north]",
                   "setblock 20 -61 4 minecraft:dropper[facing=up]")
            c.key(0x32)
            place(s,c,16,"waxed_copper_block","RECONNECTED",True)
            s.wait(",4,0,0,1,0,0,0,0,0,0,0,0,",timeout=7)
            s.wait(",4,0,99999999,0,1,0,1,1,1,1,1,1,0",timeout=7)
            issue(s,c,"stock 0 99999999","bank=0 slot=99999999 stone,slate,cap=0,1,1")
            print("User cut, mined, and reconnected a physical cross-chunk trunk",flush=True)
            time.sleep(1.5)
            mark(s,"ROUTED",'if data block 20 -61 4 Items[{id:"minecraft:stone_bricks",count:1}]')
            s.sync("tp ChrononTest 20.5 -60 4.5 180 68","setblock 20 -61 3 minecraft:redstone_block")
            time.sleep(1.6)
            mark(s,"PRODUCT","if items entity ChrononTest hotbar.1 minecraft:stone_bricks")
            place(s,c,11,"stone_bricks","PLACED",True)
            s.sync("chronon panel","chronon pipes","chronon")
            issue(s,c,"route 4 4","port=4 line=4 ")
        s.wait("ChrononTest left the game")
        s.sync("setblock 8 -60 12 air","chronon ship 3 0 99999999 slate")
        s.wait(",3,3,0,-2,-2,0,0,0,0,0,0,0,0,BARREL",start=len(s.read()),timeout=7)
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:dirt",count:1}' for i in range(27))
        s.sync("setblock 8 -60 12 minecraft:barrel[facing=up]{Items:["+slots+"]}")
        s.wait(",3,3,0,-3,0,0,0,0,0,0,0,0,",timeout=7)
        time.sleep(.45)
        s.sync("chronon","save-all flush")
    save(s,out,"play")
    log=(home/"player/logs/latest.log").read_text(encoding="utf8",errors="replace")
    player=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] (?:port=|bound=|mode=|outlet=|grid=|bank=)[^\r\n]+|Stopping!)",log)
    (out/"client.txt").write_text("\n".join(player)+"\n",encoding="ascii",newline="\n")
    return c.info


def resume(home,out,port,support):
    target=home.parent/"rebuilt"
    subprocess.run(invoke(home,"--recover",target),check=True,stdout=subprocess.DEVNULL)
    rt=qa.runtime(target)
    copy=rt.inventory(rt.checked(target,True))
    check(copy==rt.inventory(rt.checked(home,False)) and
          any(p.startswith("playerdata/") and p.endswith(".dat") for p in copy),"restore including player")
    with Live(target,port,"resume","--scan") as s:
        s.wait(",3,3,0,-3,0,0,0,0,0,0,0,0,",timeout=7)
        mark(s,"RELOADED","if block 11 -60 5 minecraft:stone_bricks if block 19 -60 5 minecraft:gold_block "
             "if block 16 -60 5 minecraft:waxed_copper_block unless items block 8 -60 4 container.* *")
        check("grid=4 recipe=auto charge=4/16" in s.sync("chronon grid 4"),"capacity after restart")
        s.sync("chronon mode 0 out","chronon route 0 3","chronon ship 0 0 99999999 slate")
        s.wait(",0,3,0,2,0,0,0,0,0,0,0,0,",timeout=7)
        time.sleep(.75)
        s.sync("chronon pipes","chronon","save-all flush")
    save(s,out,"resume")
    rt.checked(target,True)
    with Live(target,port,"reopen") as s:
        s.wait(",0,0,99999999,0,2,0,0,0,0,1,1,1,1",timeout=7)
        time.sleep(.9)
        mark(s,"ONCE",'if data block 8 -60 4 Items[{id:"minecraft:deepslate_bricks",count:1}]')
        s.sync("chronon stock 0 99999999","chronon","save-all flush")
    save(s,out,"reopen")
    rt.checked(target,True)
    if support:
        subprocess.run(invoke(target,"--recover",support.resolve()),check=True,stdout=subprocess.DEVNULL)


def run(out,mc,jar,version,port,support):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        home=Path(root)/"new"
        lock=build.install(home)
        subprocess.run(invoke(home,"--prepare"),check=True)
        try:
            info=play(home,out,mc,jar,version,port)
            resume(home,out,port,support)
        except Exception:
            for path in home.parent.glob("*/*.log"):
                if path.stem in ("play","resume","reopen"):
                    lines=path.read_text(encoding="utf8",errors="replace").splitlines()
                    print("\n".join(x for x in lines if "ERROR" in x or "Exception" in x or "chronon.live" in x)[-1800:])
                    print("\n".join(x for x in lines if "LIVE move=" not in x)[-1450:])
                    print("\n".join(lines[-16:]))
            raise
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
            os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
            bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
            server=lock,sources=sources(),client=info,port=port,files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25594)
    p.add_argument("--support",type=Path,help="optional new private installation with the verified final state")
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port,args.support)
