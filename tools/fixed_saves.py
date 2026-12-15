"""Experiment 18 control. Use the same normally closed stage-0 world for both paths."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import natural_saves as ns
from natural_saves import lab, t

SNAP=ns.EXP/"closed.zip"


def sources():
    return {**ns.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (SNAP,Path(__file__))}}


def restore(work):
    with zipfile.ZipFile(SNAP) as z:
        z.extractall(work)
    if lab.manifest(work/"world")!=json.loads((work/"world.json").read_text()):
        raise ValueError("closed world drift")


def instance(tmp,probe):
    shutil.copytree(lab.LIBRARIES,tmp/"libraries")
    shutil.copyfile(lab.HOST/"eula.txt",tmp/"eula.txt")
    (tmp/"server.properties").write_text(t.PROPS,encoding="ascii")
    (tmp/"mods").mkdir()
    shutil.copyfile(probe,tmp/"mods"/probe.name)


def run(out):
    java=t.runtime()
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        probe,classes=ns.build(tmp)
        meta=dict(sources=before,java=java,classes=classes,properties=t.PROPS,flags=lab.FLAGS,
                  order=ns.ORDER,verified=[],base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip())
        out.mkdir(parents=True,exist_ok=False)
        for f,mode in enumerate(ns.ORDER):
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                instance(work,probe)
                restore(work)
                ns.launch(work,1,f+6,mode)
                dest=out/str(f)
                dest.mkdir()
                for name in ("tick.csv","writes.csv","local.csv"):
                    shutil.copyfile(work/name,dest/name)
                print((dest/"tick.csv").read_text().splitlines()[1],flush=True)
                # All checkpoints were compared tag by tag. Independently boot one for each path.
                if f<2:
                    verify=work/"verify"
                    instance(verify,probe)
                    shutil.copytree(work/"checkpoint",verify/"world")
                    shutil.copyfile(work/"time.txt",verify/"time.txt")
                    ns.launch(verify,2,f+6,mode)
                    meta["verified"].append(f)
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    run(parser.parse_args().results)
