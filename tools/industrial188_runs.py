"""A real survival round trip and recovery to a separate, verified world generation."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import loader_industrial as build
from loader_industrial import lab,check
from outlet177_runs import qa,client,mark
import outlet177_runs as prior

EXP=lab.ROOT/"experiments/188"
LINE=99999999
# Mojang 1.21.1 version metadata in the local NeoForm cache. Jar and library hashes
# remain checked independently by live_client.runtime.
VERSION="44d9cc2011ee7a1372c8cb372903982de2ca9c90"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                            (Path(__file__),Path(qa.__file__),Path(client.__file__),Path(prior.__file__))}


def lever(z,on):
    return f"setblock 7 -59 {z} minecraft:lever[face=floor,facing=north,powered={str(on).lower()}]"


def invoke(home,*args):
    return [sys.executable,"-S","-X","utf8","-u",home/"live.py",*args]


class Live(qa.Server):
    def __enter__(self):
        self.fd=self.log.open("wb")
        env=dict(os.environ,JAVA_TOOL_OPTIONS="-Dchronon.trace=true")
        self.proc=subprocess.Popen(invoke(self.home,"--port",str(self.port),*self.options),cwd=self.home,
                stdin=subprocess.PIPE,stdout=self.fd,stderr=subprocess.STDOUT,text=True,encoding="ascii",env=env)
        try:
            self.wait("LIVE ready",timeout=100)
            self.wait("Done (")
        except BaseException:
            self.__exit__(True,None,None)
            raise
        return self


    def __exit__(self,*exc):
        # Use the same isolated controller with this demo's mod topology.
        super().__exit__(True,None,None)
        if exc[0] is None:
            text=self.read()
            check(self.proc.returncode==0 and "All dimensions are saved" in text and
                  not any(s in text for s in ("Failed to save","Failed to store","Exception in thread",
                  "Encountered an unexpected","Unknown or incomplete","<--[HERE]")),"failed server "+str(self.log))
            check(re.findall(r"LIVE module=(\w+) provider=",text)==
                  ["kiln","mill","breaker","panel","outlet"] and text.count("LIVE tickHook=1")==1,"module order")


def command(c,words):
    c.key(0x54)
    time.sleep(.4)
    for char in words:
        check(c.user.PostMessageW(c.window(),0x102,ord(char),1),"chat input")
    time.sleep(.35)
    c.key(0x0d)


def save(s,out,j):
    qa.runtime(s.home).checked(s.home,True)
    build.legacy.shared.snapshot(s.home/"world",out,j)
    raw=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |move=|ready |signal=)|ChrononTest (?:joined|left) the game|"
                   r"\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(raw)+"\n",encoding="ascii",newline="\n")


def play(home,out,mc,jar,version,port):
    with Live(home,port,"play") as s:
        with patch.object(client,'VERSION',VERSION),client.Client(home/"player",mc,jar,version,port) as c:
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            command(c,"/chronon route 0 "+str(LINE))
            s.wait("LIVE reply port=0 line=99999999")
            print("Survival player routed input",flush=True)
            s.sync("chronon route 2 99999999",
                   "setblock 6 -59 4 minecraft:hopper[facing=down]",
                   'setblock 7 -61 7 minecraft:dropper[facing=up]{Items:[{Slot:0b,id:"minecraft:cobblestone",count:1}]}',
                   "tp ChrononTest 7.5 -60 7.5 180 68","setblock 7 -61 8 minecraft:redstone_block")
            time.sleep(1.6)
            mark(s,"RAW","if items entity ChrononTest hotbar.0 minecraft:cobblestone")
            s.sync("setblock 6 -59 5 minecraft:polished_andesite","tp ChrononTest 6.5 -58 5.1 180 68")
            time.sleep(.68)
            c.key(0x51)
            s.wait(",0,99999999,0,0,1,0,1,0,0,0,0,0,",timeout=6)
            s.sync(lever(4,True),"item replace block 6 -60 2 container.0 with minecraft:coal 1")
            s.wait(",2,99999999,1,0,3,1,1,0,0,0,0,0,",timeout=6)
            s.sync(lever(2,True))
            s.wait(",0,99999999,1,-1,-1,0,0,0,0,0,1,0,",timeout=6)
            mark(s,"PAID","unless items entity ChrononTest hotbar.* * unless items block 6 -60 4 container.* *")
            s.sync("chronon line 99999999","setblock 8 -61 2 minecraft:hopper[facing=south]",
                   "setblock 8 -61 3 minecraft:hopper[facing=west]",
                   "setblock 7 -61 3 minecraft:dropper[facing=up]",lever(2,False))
            s.wait(",2,99999999,1,1,0,0,0,0,0,0,0,0,",timeout=6)
            time.sleep(1.5)
            mark(s,"ROUTED",'if data block 7 -61 3 Items[{id:"minecraft:stone_bricks",count:1}]')
            s.sync("tp ChrononTest 7.5 -60 3.5 180 68","setblock 7 -61 4 minecraft:redstone_block")
            time.sleep(1.6)
            mark(s,"PRODUCT","if items entity ChrononTest hotbar.0 minecraft:stone_bricks")
            s.sync("tp ChrononTest 3.5 -60 3.5 0 39")
            time.sleep(1.1)
            c.click()
            time.sleep(.8)
            mark(s,"PLACED","if block 3 -60 5 minecraft:stone_bricks unless items entity ChrononTest hotbar.* *")
            s.sync("chronon panel","chronon","chronon line 99999999")
            print("Survival round trip verified",flush=True)
        s.wait("ChrononTest left the game")
        s.sync("setblock 8 -60 12 air",
               "item replace block 6 -60 12 container.0 with minecraft:cobbled_deepslate 1",
               "item replace block 6 -60 12 container.1 with minecraft:coal 1")
        s.wait(",3,3,1,-2,0,0,0,0,0,0,0,1,")
        slots=",".join('{Slot:'+str(i)+'b,id:"minecraft:dirt",count:1}' for i in range(27))
        s.sync("setblock 8 -60 12 minecraft:barrel[facing=up]{Items:["+slots+"]}")
        s.wait(",3,3,1,-3,0,0,0,0,0,0,0,1,")
        time.sleep(.4)
        s.sync("chronon","save-all flush")
    save(s,out,"play")
    log=(home/"player/logs/latest.log").read_text(encoding="utf8",errors="replace")
    player=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] port=0 [^\r\n]+|Stopping!)",log)
    (out/"client.txt").write_text("\n".join(player)+"\n",encoding="ascii",newline="\n")
    return c.info


def recover(home,out,port):
    with Live(home,port,"resume","--scan") as s:
        s.wait(",3,3,1,-3,0,0,0,0,0,0,0,1,")
        mark(s,"RELOADED","if block 3 -60 5 minecraft:stone_bricks unless items block 8 -60 4 container.* *")
        s.sync("chronon route 0 3",lever(4,False))
        # The player's dropper still powers the gold marker from below. Merely
        # releasing the lever must not allow the remapped port to take a brick.
        s.wait(",0,3,1,-1,-1,0,0,0,0,0,0,1,",timeout=7)
        mark(s,"SECOND_GATE","if block 7 -59 4 minecraft:lever[powered=false] "
             "if block 7 -61 4 minecraft:redstone_block unless items block 8 -60 4 container.* *")
        s.sync("setblock 7 -61 4 minecraft:polished_andesite")
        s.wait(",0,3,1,2,0,0,0,0,0,0,0,0,",timeout=7)
        time.sleep(.75)
        s.sync("chronon","save-all flush")
    save(s,out,"resume")
    rt=qa.runtime(home)
    before=(home/"sealed.json").read_bytes()
    run=Live(home,port,"interrupted")
    with run as s:
        s.sync("item replace block 6 -60 12 container.0 with minecraft:cobbled_deepslate 1",
               "item replace block 6 -60 4 container.0 with minecraft:coal 1")
        s.wait(",0,3,1,2,0,0,0,0,0,0,0,0,")
        mark(s,"UNSEALED",'if data block 8 -60 4 Items[{id:"minecraft:deepslate_bricks",count:2}]')
        s.sync("save-all flush")
    # A clean stop has advanced the pointer. Roll back just that pointer in this disposable
    # fault fixture to reproduce a crash between saving files and publishing the next seal.
    save(run,out,"interrupted")
    (home/"sealed.json").write_bytes(before)
    (home/"session.open").write_text("fault injection\n",encoding="ascii")
    checks=[]
    def refused(args,message):
        r=subprocess.run(invoke(home,*args),capture_output=True,timeout=30)
        check(r.returncode!=0 and message in r.stderr.decode("utf8",errors="replace"),message)
        checks.append(message)
    refused(["--status"],"unclean shutdown")
    # The backup itself must not accept even a valid older ledger in a newer world.
    source=rt.checked(home,False)
    dst=source/"data/command_storage_chronon.dat"
    clean=dst.read_bytes()
    try:
        shutil.copyfile(out/"play.dat",dst)
        refused(["--recover",str(home.parent/"mixed")],"mixed or changed generation")
    finally:
        dst.write_bytes(clean)
    target=home.parent/"restored"
    subprocess.run(invoke(home,"--recover",target),check=True,stdout=subprocess.DEVNULL)
    check(rt.inventory(target/"world")==rt.inventory(source),"generation copy")
    names=rt.inventory(target/"world")
    check(any(p.startswith("playerdata/") and p.endswith(".dat") for p in names),"player file")
    with Live(target,port,"recovered") as s:
        mark(s,"GENERATION",'if block 3 -60 5 minecraft:stone_bricks if data block 8 -60 4 Items[{id:"minecraft:deepslate_bricks",count:1}]')
        s.sync("chronon line 3","chronon","save-all flush")
        time.sleep(.9)
    save(s,out,"recovered")
    (out/"fault.txt").write_text("\n".join(checks+["all files matched including playerdata"])+"\n",
                                  encoding="ascii",newline="\n")


def run(out,mc,jar,version,port):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        home=Path(root)/"new"
        lock=build.install(home)
        subprocess.run(invoke(home,"--prepare"),check=True)
        try:
            info=play(home,out,mc,jar,version,port)
            recover(home,out,port)
        except Exception:
            for p in home.parent.glob("*/*.log"):
                if p.stem in ("play","resume","recovered","interrupted"):
                    print(p.stem,p.read_text(encoding="utf8",errors="replace")[-2030:])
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
    p.add_argument("--port",type=int,default=25579)
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port)
