"""Generate the fixed world for experiment 19 on a loopback-only private server."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import fixed_saves as fixed
from fixed_saves import ns, lab, t

EXP=lab.ROOT/"experiments/19"
BASE=t.EXP/"snapshot.zip"
PREP=[EXP/"Barrels.java",EXP/"Prepare.java"]


def build(tmp,files,mixins):
    old=ns.SOURCES,ns.MIXINS
    try:
        ns.SOURCES,ns.MIXINS=files,mixins
        return ns.build(tmp)
    finally:
        ns.SOURCES,ns.MIXINS=old


def start(work,f,marker):
    log=lab.WORK/f"queue19-{f}-{marker}.log"
    print("Starting",f,marker,flush=True)
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,f"-Dchronon.fork={f}","@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    if rc.returncode or text.count(marker+"_19")!=1 or "Failed to save" in text:
        raise RuntimeError(log)


def generate(out):
    java=t.runtime()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        probe,classes=build(tmp,PREP,["Prepare"])
        work=tmp/"worldgen"
        fixed.instance(work,probe)
        with zipfile.ZipFile(BASE) as z:
            z.extractall(work)
        if (work/"world/region/r.6.6.mca").exists():
            raise ValueError("previously generated")
        start(work,-1,"PREPARED")
        shutil.copytree(work/"world",out/"world")
        data=dict(java=java,classes=classes,properties=t.PROPS,world=lab.manifest(out/"world"),
                  sources={p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in [BASE,*PREP,Path(__file__)]})
        (out/"seed.json").write_text(json.dumps(data,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    generate(p.parse_args().out)
