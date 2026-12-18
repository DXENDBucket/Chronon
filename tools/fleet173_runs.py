"""One local stop among 311296 native lines, unpaced waiting excluded, actual running server."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import loader_live as build
import live_testbed as qa
from loader_live import check,lab

EXP=lab.ROOT/"experiments/173"
JOBS=[str(i)+k for i,order in enumerate(["RS","SR","RS"]) for k in order]
LINES=311296
SELECTED=155648
HOLD=128


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),Path(qa.__file__))}


def sample(home,out,j,port):
    opts=["-Dchronon.capture=true","-Xlog:gc:file=pauses.log:uptimenanos,tags"]
    if j.endswith("R"):
        opts.append("-Dchronon.scalar=true")
    with qa.Server(home,port,"trial",*opts) as s:
        s.sync("tick freeze")
        time.sleep(.5)
        s.sync("setblock 7 -59 4 minecraft:lever[face=floor,powered=true]",
               f"chronon start {LINES} 2",f"chronon watch {SELECTED}",f"tick step {HOLD}")
        # Warm-up with a deterministic intervention. No changes to the rate of simulation.
        time.sleep(HOLD/20+.4)
        for _ in range(40):
            sample=s.sync("chronon")
            if f"phase={HOLD}/1033" in sample: break
            time.sleep(.5)
        else: raise ValueError("step failed\n"+sample[-400:])
        s.sync(f"chronon line {SELECTED}",f"chronon line {SELECTED+1}",
               "setblock 7 -59 4 minecraft:lever[face=floor,powered=false]","tick unfreeze")
        time.sleep(48)
        s.wait("LIVE complete ",timeout=130)
        s.sync("chronon",f"chronon line {SELECTED}","save-all flush")
    lines=[l.split("LIVE ",1)[1] for l in s.read().splitlines() if "LIVE " in l and "LIVE_SYNC" not in l]
    check(not any("players=1" in l for l in lines),"nonisolated run")
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"live.csv").read_bytes(),mtime=0))
    shutil.copyfile(home/"pauses.log",out/(j+"-gc.txt"))
    shutil.copyfile(home/"world/data/command_storage_chronon.dat",out/(j+".dat"))


def run(out,port):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        seed=Path(folder)/"template"
        installed=build.install(seed)
        subprocess.run([sys.executable,"-S","-X","utf8",seed/"live.py","--prepare"],check=True)
        snapshot=lab.manifest(seed/"world")
        for j in JOBS:
            print("Starting",j,flush=True)
            with tempfile.TemporaryDirectory(dir=folder) as root:
                home=Path(root)/"live"
                shutil.copytree(seed,home)
                check(lab.manifest(home/"world")==snapshot,"snapshot")
                try:
                    sample(home,out,j,port)
                except Exception:
                    print((home/"trial.log").read_text(encoding="utf8")[-1300:])
                    raise
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),sources=sources(),server=installed,flags=lab.FLAGS,jobs=JOBS,
              snapshot=snapshot,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--port",type=int,default=25577)
    args=parser.parse_args()
    run(args.output,args.port)
