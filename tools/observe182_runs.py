"""Run real paired Java 1.21.1 servers against identical snapshots and port schedules."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

import loader_foundry as build
import workshop_server as qa
from loader_foundry import lab,check

EXP=lab.ROOT/"experiments/182"
JOBS=[f"{index}{name}{arm}" for index,scenes in enumerate(
      (("L","H"),("H","L"),("H","L"))) for name in scenes
      for arm in ("RS" if (index%2==0)==(name=="L") else "SR")]


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(qa.__file__),Path(__file__))}


def fixture(home,port):
    with qa.Server(home,port,"setup","-Dchronon.capture=true","-Dchronon.qa.trial=true") as s:
        for x in range(1,16,2):
            result=s.sync(f"fill {x} 0 0 {x} 127 15 minecraft:barrel[facing=up]")
            check("2048" in result or "2,048" in result,"fixture "+result[-500:])
        s.sync("save-all flush")


def sample(home,out,j,port):
    lines=1000000 if j[1]=="L" else 100000000
    options=["-Dchronon.capture=true","-Dchronon.qa.trial=true","-Dchronon.qa.lines="+str(lines),
             "-Xlog:gc:file=trial-gc.log:uptimenanos,tags"]
    if j[-1]=="R": options.append("-Dchronon.scan=true")
    with qa.Server(home,port,"trial",*options) as s:
        s.sync("tick sprint 3200t","chronon trial")
        s.wait("LIVE complete ",timeout=240)
        s.wait("Sprint completed",timeout=30)
        s.sync("save-all flush")
    log=s.read()
    check("joined the game" not in log and "left the game" not in log,"players")
    clean=re.findall(r"(?:LIVE (?:ready |complete |module=|tickHook=)|Sprint completed|All dimensions are saved)[^\r\n]*",log)
    (out/(j+".txt")).write_text("\n".join(clean)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"live.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)


def run(out,port):
    import sys
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        seed=Path(folder)/"seed"
        installed=build.install(seed)
        subprocess.run([sys.executable,"-S","-X","utf8",seed/"live.py","--prepare"],check=True)
        fixture(seed,port)
        snapshot=lab.manifest(seed/"world")
        for j in JOBS:
            print("Starting",j,flush=True)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                home=Path(tmp)/"trial"
                shutil.copytree(seed,home)
                check(lab.manifest(home/"world")==snapshot,"world")
                try: sample(home,out,j,port)
                except BaseException:
                    print((home/"trial.log").read_text(encoding="utf8",errors="replace")[-1700:])
                    raise
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),sources=sources(),server=installed,flags=lab.FLAGS,jobs=JOBS,
              snapshot=snapshot,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
