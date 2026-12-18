"""Use a real unmodded vanilla client to operate the workshop, then cold-load the resulting world."""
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

import live_client as client
import live_testbed as qa
import loader_live as build
from loader_live import check,lab

EXP=lab.ROOT/"experiments/172"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                             (Path(__file__),Path(qa.__file__),Path(client.__file__))}


def require_state(s,what,flag):
    line=s.sync("execute if block "+what+" run say PROOF_"+flag)
    check("[Server] PROOF_"+flag in line,flag)


def save(home,out,job,log):
    build.legacy.shared.snapshot(home/"world",out,job)
    raw=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |event=|ready |signals=)|ChrononTest (?:joined|left) the game|"
                   r"\[Server\] PROOF_|All dimensions are saved)[^\r\n]*",log)
    (out/(job+".txt")).write_text("\n".join(raw)+"\n",encoding="ascii",newline="\n")


def play(home,out,mc,jar,version,port,images):
    with qa.Server(home,port,"join","-Dchronon.trace=true") as s:
        with client.Client(home/"vanilla",mc,jar,version,port) as c:
            s.wait(client.PLAYER+" joined the game",timeout=150)
            print("Joined with vanilla 1.21.1",flush=True)
            time.sleep(5)
            c.demo()
            s.wait("mode=shared lines=311296 stacks=2 phase=0/",timeout=12)
            s.sync("chronon start 10 1","tp ChrononTest 7.5 -60 6.5 180 13")
            time.sleep(1.4)
            if images:
                c.key(0x71)
                time.sleep(.6)
            c.click()
            time.sleep(.8)
            require_state(s,"7 -59 4 minecraft:lever[powered=true]","HOLD")
            s.sync("item replace block 6 -60 4 container.0 with minecraft:cobblestone 4")
            s.wait(",0,cancel,0,0")
            s.sync("chronon line 0","chronon line 1","chronon")
            time.sleep(.7)
            s.sync("chronon line 0","chronon line 1")
            c.click()
            time.sleep(.45)
            require_state(s,"7 -59 4 minecraft:lever[powered=false]","RESUME")
            s.sync("tp ChrononTest 8.5 -60 2.5 0 18")
            time.sleep(1.1)
            c.click()
            time.sleep(.6)
            require_state(s,"8 -60 4 minecraft:barrel[open=true]","OPEN")
            s.sync("setblock 6 -59 4 minecraft:hopper[facing=down]",
                   "item replace block 6 -59 4 container.0 with minecraft:cobblestone 3")
            s.wait(",0,finish,6,7",timeout=12)
            require_state(s,"8 -60 4 minecraft:barrel[open=true]","STILL_OPEN")
            if images:
                c.key(0x71)
                time.sleep(.6)
            c.key(0x1b)
            time.sleep(.6)
            require_state(s,"8 -60 4 minecraft:barrel[open=false]","CLOSED")
            s.sync("chronon watch 155648","tp ChrononTest 7.5 -60 6.5 180 13")
            time.sleep(1.2)
            c.click()
            time.sleep(.6)
            require_state(s,"7 -59 4 minecraft:lever[powered=true]","SECOND_HOLD")
            s.sync("chronon","chronon line 155648","chronon line 155649","save-all flush")
        s.wait(client.PLAYER+" left the game")
        s.sync("chronon","save-all flush")
    save(home,out,"play",s.read())
    log=(home/"vanilla/logs/latest.log").read_text(encoding="utf8",errors="replace")
    facts=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] physical=[^\r\n]+|Stopping!)",log)
    (out/"client.txt").write_text("\n".join(facts)+"\n",encoding="ascii",newline="\n")
    if images:
        images.mkdir(parents=True,exist_ok=False)
        for p in (home/"vanilla/screenshots").glob("*.png"):
            shutil.copyfile(p,images/p.name)
    print("Restoring native exceptions and real inventories",flush=True)
    with qa.Server(home,port,"cold","-Dchronon.trace=true") as s:
        s.sync("chronon","chronon line 155648","chronon line 155649")
        time.sleep(.7)
        s.sync("chronon line 155648","chronon line 155649","setblock 7 -59 4 minecraft:lever[face=floor,powered=false]",
               "item replace block 6 -60 4 container.0 with minecraft:cobblestone 1")
        s.wait(",0,finish,7,8")
        s.sync("item replace block 6 -60 4 container.0 with minecraft:dirt 3","chronon")
        time.sleep(1.1)
        s.sync("chronon line 155648","chronon line 155649","save-all flush")
    save(home,out,"cold",s.read())
    return c.info


def run(out,mc,jar,version,port=25577,images=None):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        home=Path(root)/"Chronon Live"
        lock=build.install(home)
        subprocess.run([sys.executable,"-S","-X","utf8",home/"live.py","--prepare"],cwd=home.parent,check=True)
        try:
            info=play(home,out,mc,jar,version,port,images)
        except Exception:
            if (home/"join.log").exists(): print((home/"join.log").read_text(encoding="utf8")[-1500:])
            raise
        check(qa.runtime(home).verify(home)["files"]==lock,"runtime drift")
        m=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
            os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
            bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
            server=lock,sources=sources(),client=info,port=port,files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(m,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25577)
    p.add_argument("--images",type=Path)
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port,args.images)
