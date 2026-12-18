"""Exercise a native withdrawal through a real barrel, hopper, dropper and survival player."""
import argparse
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

import loader_workshop as build
import live_client as client
import workshop_server as qa
from loader_workshop import lab,check

EXP=lab.ROOT/"experiments/177"
LEVER="setblock 8 -59 6 minecraft:lever[face=floor,facing=south,powered={}]"
OFF=LEVER.format("false")
ON=LEVER.format("true")
POS="8 -60 7"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                            (Path(__file__),Path(qa.__file__),Path(client.__file__))}


def mark(s,label,condition):
    result=s.sync(f"execute {condition} run say VERIFIED_{label}")
    check("[Server] VERIFIED_"+label in result,label+"\n"+result[-250:])


def save(home,out,j,s):
    build.legacy.shared.snapshot(home/"world",out,j)
    raw=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |event=|ready |signal=|port=)|ChrononTest (?:joined|left) the game|"
                   r"\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(raw)+"\n",encoding="ascii",newline="\n")


def play(home,out,mc,jar,version,port):
    with qa.Server(home,port,"play","-Dchronon.trace=true") as s:
        with client.Client(home/"vanilla",mc,jar,version,port) as c:
            s.wait(client.PLAYER+" joined the game",timeout=150)
            print("Survival client joined",flush=True)
            time.sleep(4)
            c.demo()
            s.wait("mode=pulse lines=1000000 stacks=2 time=0",timeout=14)
            s.sync("chronon start 20 1","tp ChrononTest 6.5 -60 7.5 -90 29")
            s.wait(",2,finish,3,4")
            s.sync(ON)
            s.wait(",2,cancel,4,4",timeout=5)
            mark(s,"POWER","if block 8 -59 6 minecraft:lever[powered=true]")
            c.click()
            time.sleep(.85)
            mark(s,"OPEN",f"if block {POS} minecraft:barrel[open=true]")
            c.key(0x71)
            s.sync("setblock 7 -61 7 minecraft:dropper[facing=up]",
                   "setblock 7 -61 6 minecraft:hopper[facing=south]",
                   "setblock 8 -61 7 minecraft:hopper[facing=west]")
            time.sleep(2.1)
            four='if data block 7 -61 7 Items[{id:"minecraft:stone",count:4}]'
            mark(s,"OPEN_DRAIN",f"if block {POS} minecraft:barrel[open=true] "+four)
            c.key(0x1b)
            time.sleep(.5)
            mark(s,"CLOSED",f"if block {POS} minecraft:barrel[open=false]")
            spec="items entity ChrononTest hotbar.0 minecraft:stone"
            for k in ("TAKE","TAKE_AGAIN"):
                s.sync("tp ChrononTest 7.5 -60 7.5 180 68","setblock 7 -61 8 minecraft:redstone_block")
                time.sleep(.55)
                s.sync("setblock 7 -61 8 minecraft:polished_andesite")
                time.sleep(1.1)
                mark(s,k,"if "+spec+' if data block 7 -61 7 Items[{id:"minecraft:stone",count:3}]')
                c.key(0x71)
                if k=="TAKE":
                    s.sync("tp ChrononTest 7.5 -60 7.1 180 68")
                    time.sleep(.7)
                    c.key(0x51)
                    time.sleep(1.9)
                    print(s.sync("data get entity ChrononTest Inventory","data get block 7 -61 7 Items",
                                 "data get block 7 -61 6 Items","data get entity @e[type=item,limit=1] Pos")[-760:])
                    mark(s,"RETURN","unless "+spec+" "+four)
            s.sync("tp ChrononTest 3.5 -60 3.5 0 39")
            time.sleep(1.1)
            c.click()
            time.sleep(.7)
            mark(s,"PLACED","if block 3 -60 5 minecraft:stone")
            mark(s,"SPENT","unless "+spec)
            c.key(0x71)
            print("Survival exchange and placement verified",flush=True)
            s.sync("chronon line 0","chronon watch 155648",
                   "setblock 7 -59 4 minecraft:lever[face=floor,powered=true]",
                   "setblock 9 -61 7 minecraft:barrel","setblock 8 -61 7 minecraft:hopper[facing=east]",OFF)
            s.wait(",2,finish,6,7")
            s.sync(ON)
            time.sleep(1.7)
            mark(s,"DOWNSTREAM",'if data block 9 -61 7 Items[{id:"minecraft:stone",count:3}]')
            mark(s,"EMPTY_HOPPER","unless items block 8 -61 7 container.* *")
            s.sync("chronon line 155648","chronon line 155649")
            time.sleep(.8)
            s.sync("chronon line 155648","chronon line 155649",
                   "setblock 8 -61 7 minecraft:polished_andesite",
                   "item replace block 8 -60 7 container.0 with minecraft:dirt 3",OFF)
            s.wait(",2,finish,7,8")
            s.sync(ON,"chronon","save-all flush")
        s.wait(client.PLAYER+" left the game")
        s.sync("save-all flush")
    save(home,out,"play",s)
    log=(home/"vanilla/logs/latest.log").read_text(encoding="utf8",errors="replace")
    facts=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] physical=[^\r\n]+|Stopping!)",log)
    (out/"client.txt").write_text("\n".join(facts)+"\n",encoding="ascii",newline="\n")
    print("Restoring previous withdrawal",flush=True)
    with qa.Server(home,port,"cold","-Dchronon.trace=true") as s:
        s.wait(",2,cancel,8,8")
        mark(s,"RESTORED",'if block 3 -60 5 minecraft:stone if data block 8 -60 7 Items[{Slot:1b,id:"minecraft:stone",count:1}]')
        s.sync("chronon line 155648","chronon watch 0","chronon",OFF)
        s.wait(",2,finish,8,9")
        s.sync(ON,"chronon line 0","chronon line 155648","save-all flush")
        time.sleep(.6)
    save(home,out,"cold",s)
    return c.info


def run(out,mc,jar,version,port,images):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        home=Path(root)/"Workshop"
        lock=build.install(home)
        subprocess.run([sys.executable,"-S","-X","utf8",home/"live.py","--prepare"],check=True)
        try:
            info=play(home,out,mc,jar,version,port)
        except Exception:
            for name in ("play","cold"):
                if (home/(name+".log")).exists():
                    print((home/(name+".log")).read_text(encoding="utf8")[-1450:])
            raise
        finally:
            if images and (home/"vanilla/screenshots").exists():
                shutil.copytree(home/"vanilla/screenshots",images)
        m=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
               os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
               bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),
               flags=lab.FLAGS,server=lock,sources=sources(),client=info,port=port,files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25578)
    p.add_argument("--images",type=Path)
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port,args.images)
