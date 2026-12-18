"""Cold start one installed distribution, including a discarded real JVM after save-all flush."""
import argparse
import importlib.util
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

import loader_demo as build
from loader_demo import lab,check
from shared139_runs import snapshot

EXP=lab.ROOT/"experiments/169"
# job, starting selection, last executed phase, last selected phase, kind
JOBS=(("seed",-1,0,0,"seed"),("continuous",0,18,18,"advance"),("first",0,7,7,"advance"),
      ("transfer",7,8,8,"advance"),("fault",8,9,8,"advance"),("cancel",8,9,9,"advance"),
      ("finish",9,18,18,"advance"),("inspect",18,18,18,"inspect"))


def controller(file):
    spec=importlib.util.spec_from_file_location("chronon_boot",file)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sources():
    return build.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def capture(home,out):
    mod=controller(home/"chronon.py")
    installed=mod.verify(home)
    cli=[sys.executable,"-S","-X","utf8",home/"chronon.py"]
    base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip()
    events=[]
    for job,start,end,selected,kind in JOBS:
        print("Demo",job,start,end,flush=True)
        before=mod.current(home)
        check((before["step"] if before else -1)==start,"starting version")
        prior={p.name for p in (home/"states").iterdir()} if (home/"states").exists() else set()
        if job in ("seed","fault","continuous"):
            with mod.exclusive(home):
                mod.verify(home)
                dest,reported=mod.launch(home,lab.BIN/"java",kind,start,end,before,interrupt=job=="fault")
                if job=="continuous":
                    # Make the reference a separate branch. All later launches see the original immutable seed.
                    check(reported["parent"]==before["id"],"reference ancestry")
                    token=(home/"states"/before["id"]/"committed.json").read_bytes()
                    path=home/"reference-reset"
                    path.write_bytes(token)
                    path.replace(home/"current.json")
        else:
            cmd=["--inspect"] if kind=="inspect" else ["--until",str(end)]
            subprocess.run([*cli,*cmd],cwd=home.parent,check=True,timeout=400)
            created,={p.name for p in (home/"states").iterdir()}-prior
            dest=home/"states"/created
        after=mod.current(home)
        if job=="continuous":
            check(after==before,"reference changed seed")
            after=reported
        check(after["step"]==selected,"wrong commit")
        committed=job not in ("fault","inspect")
        check((dest/"committed.json").exists()==committed,"unexpected publication")
        if committed:
            check(after["id"]==dest.name and after["parent"]==(before["id"] if before else None),"lineage")
        else:
            check(after==before,"failed run published")
        check(mod.verify(home)==installed,"runtime drift")
        log=(dest/"server.log").read_text(encoding="utf8",errors="replace")
        lines=re.findall(r"(?:CHRONON |SH |BARRIER_)[^\r\n]*",log)
        (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
        snapshot(dest/"world",out,job)
        events.append(dict(job=job,start=start,end=end,selected=selected,
            rc=int((dest/"exit.txt").read_text()),flush_markers=log.split("BARRIER_saved",1)[0].count("All dimensions are saved"),
            origin=before["id"] if before else "",attempt=dest.name,chosen=after["id"],
            selected_digest=after["sha256"],flushed="BARRIER_saved" in lines,
            stopped="All dimensions are saved" in log.rsplit("BARRIER_saved",1)[1]))
    subprocess.run([*cli,"--until","18"],cwd=home.parent,check=True)
    check(mod.current(home)==after and len(list((home/"states").iterdir()))==len(JOBS),"duplicate execution")
    meta=dict(base=base,files=lab.manifest(out),sources=sources(),installation=installed["files"],
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),flags=lab.FLAGS,events=events,bundle=lab.digest(build.base.BUNDLE),
              mappings=lab.digest(build.base.MAPPINGS))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        home=Path(tmp)/"Chronon demo"
        build.install(home)
        capture(home,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
