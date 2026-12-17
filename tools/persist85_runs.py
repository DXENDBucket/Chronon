"""Capture the actual Anvil record while the server is running, before any clean shutdown save."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import flow83_runs as d
from flow83_runs import check,lab,base,ref,c
import line48_report as n

EXP=lab.ROOT/"experiments/85"
JAVA=EXP/"Save85.java"
STEPS=(0,11,16,23,32)
JOBS=["host85","fast85","missing85"]


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                       for p in (Path(__file__),JAVA,Path(n.__file__),Path(n.nbt.__file__))}


def generated(job):
    epoch=d.generated(job!="host85")
    if job=="missing85":
        epoch=ref.replace(epoch,[("world.blockEntityChanged(m.getBlockPos());","// negative control")])
    return epoch


def hashes():
    return {j:hashlib.sha256(generated(j).encode()).hexdigest() for j in JOBS}


def build(folder,a,job):
    epoch=folder/"Epoch67.java"
    epoch.write_text(generated(job),encoding="utf8",newline="\n")
    src=JAVA
    hooks=d.e.MIXINS
    if job=="host85":
        src=ref.generated(folder,JAVA,[("Epoch67.select('C')","Epoch67.select('P')")])
        hooks=["Watch67","Tag67"]
    java=[c.CLOSED,*d.e.CORE[:-1],epoch,d.FLOW,d.COOL,src]
    return ref.jar(folder,a,java,["Cool65",*hooks])


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources(),generated=hashes(),regions={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        a=ref.build(tmp,"A")
        meta["jars"]={"A":lab.digest(a)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            probe=build(folder,a,job)
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
                for t in STEPS:
                    disk=Path(work)/f"step{t}.mca"
                    name=f"{job}-{t}.bin"
                    meta["regions"][name]=lab.digest(disk)
                    (out/name).write_bytes(n.nbt.region(disk.read_bytes())[33])
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
