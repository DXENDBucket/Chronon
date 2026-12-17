"""Measure actual dirty and notification calls in the hopper/barrel part of a line."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import epoch67_runs as e
from epoch67_runs import lab,base,check,ref,c

EXP=lab.ROOT/"experiments/83"
FLOW=EXP/"Flow83.java"
OBS=EXP/"Observer83.java"
COOL=EXP.parent/"65/Cool65.java"
JOBS=["observe83","flow83","stale83"]


def sources():
    return e.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (FLOW,OBS,COOL,Path(__file__))}


def generated(enabled=True):
    src=e.CORE[-1].read_text(encoding="utf8")
    code=ref.replace(src,[("world=null; epoch=null;","Flow83.clear(); world=null; epoch=null;"),
                    ("private static boolean allowed","static boolean allowed")])
    if enabled:
        code=ref.replace(code,[("if (!finish || !allowed(b))",
                        "if (finish && Flow83.commit(b)) return true;\n        if (!finish || !allowed(b))")])
    return code


def core(folder,enabled):
    path=folder/"Epoch67.java"
    path.write_text(generated(enabled),encoding="utf8",newline="\n")
    return [*e.CORE[:-1],path,FLOW]


def hashes():
    return {str(b):hashlib.sha256(generated(b).encode()).hexdigest() for b in (False,True)}


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources(),generated=hashes())
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        a=ref.build(tmp,"A")
        meta["jars"]={"A":lab.digest(a)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            spy=folder/"Spy60.java"
            spy.write_text(c.SPY[0].read_text(encoding="utf8").replace("Observer60","Observer83"),
                           encoding="utf8",newline="\n")
            mixins=[x for x in e.MIXINS if not (x=="Watch67" and job=="stale83")]
            java=[spy,OBS,COOL,c.CLOSED,*core(folder,job!="observe83")]
            probe=ref.jar(folder,a,java,["Spy60","Cool65",*mixins])
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
