"""Attempt double withdrawals through full, removed and restored barrels, then explicitly retire credits."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import outlet177_runs as play
from outlet177_runs import build,qa,lab,check,POS,ON

EXP=lab.ROOT/"experiments/180"
JOBS=("active","resume","reopen")


def sources():
    return play.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def fill():
    return [f"item replace block {POS} container.{i} with minecraft:dirt 64" for i in range(27)]


def release(i):
    return f"item replace block {POS} container.{i} with minecraft:stone 63"


def session(home,out,port):
    with qa.Server(home,port,"active","-Dchronon.trace=true") as s:
        s.sync(*fill(),"chronon start 2 1","chronon retire 3 2")
        s.wait(",0,-3,",timeout=8)
        s.sync(release(26))
        s.wait(",2,finish,0,1")
        s.wait(",0,-3,",start=s.read().index(",2,finish,0,1"))
        s.sync(f"clone {POS} {POS} 11 -60 7 replace move","chronon watch 1")
        s.wait(",1,-2,")
        play.mark(s,"REMOVED",f"if block {POS} minecraft:air unless entity @e[type=item]")
        s.sync(ON,f"setblock {POS} minecraft:barrel",*fill(),release(0),play.OFF)
        s.wait(",2,finish,1,2")
        s.wait(",1,-3,")
        s.wait("LIVE complete ",timeout=55)
        s.sync("chronon start 2 2","chronon line 0","chronon line 1","save-all flush")
        s.wait(",1,-3,128,2,63")
    play.save(home,out,"active",s)
    with qa.Server(home,port,"resume","-Dchronon.trace=true","-Dchronon.scan=true") as s:
        s.wait(",1,-3,128,2,63")
        s.sync("chronon demo",release(1))
        s.wait(",2,finish,2,3")
        s.wait(",1,-3,128,3,62")
        s.sync(ON,"chronon line 0","chronon line 1","chronon","save-all flush")
    play.save(home,out,"resume",s)
    with qa.Server(home,port,"reopen","-Dchronon.trace=true") as s:
        s.wait(",1,-1,128,3,62")
        s.sync("chronon retire 1 1","chronon")
        s.wait(",0,-1,1,0,1")
        s.sync("chronon line 0","chronon","save-all flush")
    play.save(home,out,"reopen",s)


def run(out,port):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        home=Path(tmp)/"workshop"
        server=build.install(home)
        subprocess.run([sys.executable,"-S","-X","utf8",home/"live.py","--prepare"],check=True)
        try: session(home,out,port)
        except Exception:
            for j in JOBS:
                p=home/(j+".log")
                if p.exists(): print(p.read_text(encoding="utf8",errors="replace")[-1150:])
            raise
    meta=dict(files=lab.manifest(out),sources=sources(),flags=lab.FLAGS,server=server,port=port,
              base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform())
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    a=p.parse_args()
    run(a.output,a.port)
