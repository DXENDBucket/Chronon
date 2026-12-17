"""Check a conservative barrel index against vanilla pulls and the frozen alias cases."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import scan55_contract as ref
from scan55_contract import check,base,h,lab,build

EXP=lab.ROOT/"experiments/56"
CORE=[EXP/(n+"56.java") for n in ("Proof","Tracked","Barrel")]
PROBE=[EXP/"Probe56.java",EXP/"Access56.java"]
JOBS=["baseline56","index56","replay56","frozen56"]
MIXINS=["Barrel56","Guard55"]


def guard(count=False):
    return ref.replace(ref.GUARD.read_text(encoding="utf8"),[
        ("if (barrel.isEmpty()) {",
         "if (barrel instanceof research.line.Proof56 p && p.chronon$mask56()==0) {" +
         ("\n            Gate55.skips++;" if count else ""))])


def sources():
    return ref.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*CORE,*PROBE,Path(__file__))}


def inject(folder,count=False):
    path=folder/"Guard55.java"
    path.write_text(guard(count),encoding="utf8",newline="\n")
    return path


def compile_probes(tmp,reference):
    probes={}
    for mode in ("control","index","frozen"):
        folder=tmp/mode
        folder.mkdir()
        if mode=="frozen":
            java=[*CORE,ref.ref.JAVA,ref.GATE,inject(folder)]
            mixins=MIXINS
        else:
            gate=ref.generated(folder,ref.GATE,[("private Gate55()","public static int skips;\n    private Gate55()")])
            java=[*CORE,*PROBE,gate,inject(folder,True)]
            mixins=["Access56"]+(MIXINS if mode=="index" else [])
        probes[mode]=ref.jar(folder,reference,java,mixins)
    return probes


def hashes():
    return {str(i):hashlib.sha256(guard(i).encode()).hexdigest() for i in (False,True)}


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources(),generated=hashes())
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        reference=build(tmp,"A")
        probes=compile_probes(tmp,reference)
        meta["jars"]={k:lab.digest(v) for k,v in {"A":reference,**probes}.items()}
        for job,key in zip(JOBS,["control","index","index","frozen"],strict=True):
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                h.execute(Path(work),reference,probes[key],h.SNAP,1,3,job,out)
            if key=="frozen":
                ref.check_reference(out/(job+".csv"))
            elif key=="index":
                from mask56_report import verify,read
                verify(read(out/(job+".csv")),True)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
