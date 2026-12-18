"""Cold JVM per arm. Real 20 TPS, one untouched seed, no active clients or local API jobs."""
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

import outlet177_runs as play
from outlet177_runs import build,qa,lab,check

EXP=lab.ROOT/"experiments/178"
JOBS=[str(i)+k for i,order in enumerate((
    ("V","CP","CR","SR","SP","N"),
    ("N","SP","SR","CR","CP","V"),
    ("V","SR","SP","N","CP","CR"))) for k in order]


def sources():
    return play.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def sample(home,out,j,port):
    opts=["-Dchronon.capture=true","-Xlog:gc:file=pauses.log:uptimenanos,tags"]
    vanilla=j.endswith("V")
    if vanilla: opts.append("-Dchronon.qa.vanilla=true")
    if j.endswith("R"): opts.append("-Dchronon.scan=true")
    if j.endswith("N"): opts.append("-Dchronon.qa.holds=128")
    with qa.Server(home,port,"trial",*opts) as s:
        s.sync(play.ON)
        time.sleep(13.2)
        if not vanilla:
            scene={"C":"cluster","S":"scatter","N":"demo"}[j[1]]
            s.sync("chronon "+scene)
            s.wait("LIVE complete ",timeout=140)
            s.sync("chronon","chronon line 0","chronon line 1","chronon line 100000","save-all flush")
    text=s.read()
    check("joined the game" not in text and "left the game" not in text,"external player")
    lines=[l.split("LIVE ",1)[1] for l in text.splitlines() if "LIVE " in l and "LIVE_SYNC" not in l]
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"live.csv").read_bytes(),mtime=0))
    pauses=(home/"pauses.log").read_text().splitlines()
    (out/(j+"-gc.txt")).write_text("\n".join(pauses)+"\n",encoding="ascii",newline="\n")
    if not vanilla:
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
                try: sample(home,out,j,port)
                except Exception:
                    print((home/"trial.log").read_text(encoding="utf8")[-1200:])
                    raise
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
          java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
          os=platform.platform(),sources=sources(),server=installed,flags=lab.FLAGS,jobs=JOBS,
          snapshot=snapshot,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--port",type=int,default=25578)
    args=parser.parse_args()
    run(args.output,args.port)
