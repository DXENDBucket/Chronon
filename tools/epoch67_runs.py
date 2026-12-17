"""Adversarial reentry: untouched callbacks, invalidating epochs and a missing-hook mutant."""
import argparse
from pathlib import Path
import tempfile

import notify60_contract as c
from notify60_contract import base,lab,check,ref

EXP=lab.ROOT/"experiments/67"
CORE=[EXP/(k+"67.java") for k in ("Pass","Tag","Watch","Machine","Epoch")]
MIXINS=["Tag67","Watch67","Machine67"]
OBSERVER=EXP/"Observer67.java"
JOBS=["host67","epoch67","mutant67"]


def sources():
    return c.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (*CORE,OBSERVER,Path(__file__))}


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta["sources"]=sources()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        a=ref.build(tmp,"A")
        meta["jars"]={"A":lab.digest(a)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            spy=ref.generated(folder,c.SPY[0],[("import research.line.Observer60;",
                  "import research.line.Observer67;"),("Observer60.count(pos,false)","Observer67.count(pos,false)"),
                  ("Observer60.count(pos,true)","Observer67.count(pos,true)")])
            obs=OBSERVER
            if job=="host67":
                obs=ref.generated(folder,obs,[("Epoch67.select('C')","Epoch67.select('P')")])
            mixins={"host67":["Tag67","Watch67"],"epoch67":MIXINS,
                    "mutant67":["Tag67","Machine67"]}[job]
            probe=ref.jar(folder,a,[spy,obs,c.CLOSED,*CORE],["Spy60",*mixins])
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
