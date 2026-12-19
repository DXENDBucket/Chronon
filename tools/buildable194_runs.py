"""Survival construction, teardown, reconnection, paid output, and a sealed restart."""
import argparse
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import time
from unittest.mock import patch

import industrial188_runs as prior
import loader_buildable as build
from industrial188_runs import Live,lever,command,mark,qa,client,invoke,LINE,VERSION
from loader_buildable import lab,check

EXP=lab.ROOT/"experiments/194"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                            (Path(__file__),Path(qa.__file__),Path(client.__file__),Path(prior.__file__),
                             Path(prior.prior.__file__))}


def place(s,c,x,block,label,empty):
    # The ray first hits the floor at z=5. The harness never places the machine
    # blocks, and checks the next survival inventory immediately after each click.
    s.sync(f"tp ChrononTest {x}.5 -60 3.5 0 39")
    time.sleep(.82)
    c.click()
    time.sleep(.6)
    mark(s,label,f"if block {x} -60 5 minecraft:{block} "+
         (f"unless items entity ChrononTest hotbar.* minecraft:{block}" if empty
          else "if items entity ChrononTest hotbar.0 minecraft:barrel"))


def mine(s,c):
    # WM_LBUTTONDOWN/UP only for the fresh, isolated test client.
    child=c.window()
    check(child is not None and c.user.PostMessageW(child,0x201,1,0),"start breaking")
    try:
        for _ in range(25):
            result=s.sync("execute if block 3 -60 5 minecraft:air run say VERIFIED_MINED")
            if "[Server] VERIFIED_MINED" in result: break
        else: raise RuntimeError("no block break")
    finally:
        check(c.user.PostMessageW(child,0x202,0,0),"stop breaking")


def attach(s,c):
    for words,reply in (("bind 4 3 -60 5","bound=4 at=3,-60,5 line=4"),
                        ("route 4 99999999","port=4 line=99999999")):
        pos=len(s.read())
        command(c,"/chronon "+words)
        s.wait("LIVE reply "+reply,start=pos,timeout=8)


def play(home,out,mc,jar,version,port):
    with Live(home,port,"play") as s:
        with patch.object(client,"VERSION",VERSION),client.Client(home/"player",mc,jar,version,port) as c:
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            command(c,"/chronon route 0 "+str(LINE))
            s.wait("LIVE reply port=0 line=99999999",timeout=10)
            print("Survival player connected",flush=True)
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
            s.wait(",0,99999999,0,0,1,0,1,0,0,0,0,0,",timeout=6)
            s.sync(lever(4,True),"setblock 2 -61 5 minecraft:polished_andesite")
            mark(s,"PAID","unless items entity ChrononTest hotbar.* * unless items block 6 -60 4 container.* *")
            s.sync("give ChrononTest minecraft:barrel 2")
            place(s,c,2,"barrel","INPUT",False)
            place(s,c,4,"barrel","OUTPUT",True)
            s.sync("chronon bind 4 3 -60 5","give ChrononTest minecraft:gold_block")
            s.wait("LIVE reply rejected=4 reason=CORE",timeout=5)
            place(s,c,3,"gold_block","CORE",True)
            await_signal="if block 3 -60 5 minecraft:gold_block"
            attach(s,c)
            s.sync("chronon bind 5 4 -60 5","item replace block 2 -60 5 container.0 with minecraft:coal 1")
            s.wait("LIVE reply rejected=5 reason=CONFLICT",timeout=5)
            s.wait(",4,99999999,1,0,3,1,1,0,0,0,0,0,",timeout=6)
            s.sync("setblock 3 -61 5 minecraft:redstone_block","give ChrononTest minecraft:iron_pickaxe")
            s.wait(",4,99999999,1,-1,-1,0,0,0,0,0,1,0,",timeout=7)
            mark(s,"LOCKED",await_signal+" if items entity ChrononTest hotbar.0 minecraft:iron_pickaxe "
                 "unless items block 4 -60 5 container.* *")
            mine(s,c)
            s.wait(",4,99999999,1,-2,-2,0,0,0,0,0,1,0,",timeout=6)
            s.sync("tp ChrononTest 3.5 -60 5.5 0 39")
            time.sleep(1.45)
            mark(s,"RECOVERED_CORE","if items entity ChrononTest hotbar.1 minecraft:gold_block "
                 "unless items block 4 -60 5 container.* *")
            command(c,"/chronon unbind 4")
            s.wait("LIVE reply unbound=4 retained=99999999",timeout=8)
            c.key(0x32)
            place(s,c,3,"gold_block","REBUILT",True)
            attach(s,c)
            print("Both barrels and core placed, mined core reconnected",flush=True)
            pos=len(s.read())
            s.sync("setblock 4 -61 5 minecraft:hopper[facing=north]",
                   "setblock 4 -61 4 minecraft:dropper[facing=up]",
                   "setblock 3 -61 5 minecraft:polished_andesite")
            s.wait(",4,99999999,1,1,0,0,0,0,0,0,0,0,",start=pos,timeout=7)
            time.sleep(1.4)
            mark(s,"ROUTED",'if data block 4 -61 4 Items[{id:"minecraft:stone_bricks",count:1}]')
            s.sync("tp ChrononTest 4.5 -60 4.5 180 68","setblock 4 -61 3 minecraft:redstone_block")
            time.sleep(1.6)
            mark(s,"PRODUCT","if items entity ChrononTest hotbar.1 minecraft:stone_bricks")
            place(s,c,11,"stone_bricks","PLACED",True)
            s.sync("chronon panel","chronon","chronon line 99999999")
        s.wait("ChrononTest left the game")
        s.sync("item replace block 6 -60 12 container.0 with minecraft:cobbled_deepslate 1",
               "item replace block 6 -60 12 container.1 with minecraft:coal 1",
               "item replace block 6 -60 12 container.2 with minecraft:coal[minecraft:custom_data={keep:194}]")
        s.wait(",3,3,1,0,3,1,0,1,0,0,0,0,",timeout=7)
        s.sync("setblock 8 -60 12 air")
        s.wait(",3,3,1,-2,-2,0,0,0,0,0,0,1,",timeout=7)
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:dirt",count:1}' for i in range(27))
        s.sync("setblock 8 -60 12 minecraft:barrel[facing=up]{Items:["+slots+"]}")
        s.wait(",3,3,1,-3,0,0,0,0,0,0,0,1,",timeout=7)
        time.sleep(.45)
        s.sync("chronon","save-all flush")
    prior.save(s,out,"play")
    log=(home/"player/logs/latest.log").read_text(encoding="utf8",errors="replace")
    player=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] (?:port=|bound=|unbound=)[^\r\n]+|Stopping!)",log)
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
        s.wait(",3,3,1,-3,0,0,0,0,0,0,0,1,",timeout=7)
        mark(s,"RELOADED","if block 11 -60 5 minecraft:stone_bricks if block 3 -60 5 minecraft:gold_block "
             "unless items block 8 -60 4 container.* *")
        s.sync("chronon route 0 3",lever(4,False))
        s.wait(",0,3,1,2,0,0,0,0,0,0,0,0,",timeout=7)
        time.sleep(.75)
        s.sync("chronon","save-all flush")
    prior.save(s,out,"resume")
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
                if path.stem in ("play","resume"):
                    lines=path.read_text(encoding="utf8",errors="replace").splitlines()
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
    p.add_argument("--port",type=int,default=25581)
    p.add_argument("--support",type=Path,help="optional new private installation with the verified final state")
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port,args.support)
