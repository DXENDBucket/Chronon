"""Compare real hopper ticks with and without a closed-world empty pull guard."""
import argparse
from pathlib import Path
import tempfile

import mask56_runs as m
from mask56_runs import base,h,lab,build,ref

EXP=lab.ROOT/"experiments/65"
CORE=[EXP/(n+"65.java") for n in ("Fast","Link","Pull","Store")]
PROBE=[EXP/"Probe65.java",EXP/"Cool65.java"]
JOBS=["base65","fast65","again65"]


def sources():
    return m.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*CORE,*PROBE,Path(__file__))}


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta["sources"]=sources()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        reference=build(tmp,"A")
        probes={}
        for fast in (False,True):
            folder=tmp/str(fast)
            folder.mkdir()
            mixins=["Store65","Cool65"]+(["Barrel56","Pull65"] if fast else [])
            probes[str(fast)]=ref.jar(folder,reference,[*m.CORE,*CORE,*PROBE],mixins)
        meta["jars"]={k:lab.digest(v) for k,v in {"A":reference,**probes}.items()}
        for i,job in enumerate(JOBS):
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                h.execute(Path(work),reference,probes[str(i>0)],h.SNAP,1,3,job,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
