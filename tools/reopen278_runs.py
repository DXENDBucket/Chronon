"""Cold boot the two diagnostic E worlds and the first paired B worlds with no movement probe."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
import return273_runs as prior
from return273_runs import lab,q,check,NAMES
import ground277_runs as live
from ground277_runs import pointer

EXP=lab.ROOT/"experiments/278"
JOBS={"E0":(275,"0EM"),"E1":(276,"0EM"),"B0":(277,"0BM"),"B1":(277,"1BM")}


def sources():
    return prior.sources()|live.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                          for p in (Path(__file__),EXP/"Plan.md")}


def run(args):
    root=args.cache.resolve()
    out=args.output.resolve()
    check(not root.exists() and not out.exists(),"new directories required")
    root.mkdir(parents=True)
    out.mkdir(parents=True)
    pointer.agent()
    install=q.build.install(root/"runtime")
    info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
        server=install,port=args.port,sources=sources(),clients={},files={},worlds={})
    for key,(number,j) in JOBS.items():
        cache=args.inputs[number-275].resolve()
        folder=cache/"stopped"/j
        old=cache.with_name("results-"+cache.name)/"runs"
        check((old/"manifest.json").is_file(),"missing sibling results-"+cache.name)
        print("Reopen",key,time.strftime("%H:%M:%S"),flush=True)
        info["worlds"][key]=lab.manifest(folder/"world")
        with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as temp:
            home=Path(temp)/"open"
            shutil.copytree(root/"runtime",home)
            with patch.object(prior,"JOBS",JOBS):
                info["clients"][key]=prior.trial(home,folder,args.port,(args.minecraft,args.client,args.version),
                                                 key,out,old)
            for name in NAMES:
                pointer.receipt(home/name)
                shutil.copyfile(home/name/"qa-pointer.csv",out/f"{key}-{name}-cursor.csv")
    check(info["sources"]==sources(),"changed input")
    info["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version"):p.add_argument(arg,type=Path)
    p.add_argument("inputs",nargs=3,type=Path)
    p.add_argument("--port",type=int,default=25278)
    run(p.parse_args())
