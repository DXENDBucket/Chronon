"""Test warmed barrel masks with retained mutable stacks, actual simulations and commits."""
import argparse
from pathlib import Path
import tempfile

import mask56_runs as m
from mask56_runs import check,base,h,lab,build,ref

EXP=lab.ROOT/"experiments/57"
GUARD=EXP/"Guard57.java"
TEST=[EXP/"Probe57.java",EXP/"Count57.java"]
FROZEN=m.EXP/"runs/manifest.json"
JOBS=["base57","zero57","bits57","cases57","old57"]
MIXINS=["Barrel56","Guard57"]


def sources():
    return m.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*TEST,GUARD,FROZEN,Path(__file__))}


def instrument(folder,owner):
    pairs=[("ci.setReturnValue(Boolean.FALSE);","research.line.Gate55.skips++; ci.setReturnValue(Boolean.FALSE);")]
    if owner=="Probe57":
        pairs=[("int slot=Integer.numberOfTrailingZeros(bits);",
                "int slot=Integer.numberOfTrailingZeros(bits); research.line.Probe57.read();"),
               ("ci.setReturnValue(Boolean.FALSE);","research.line.Probe57.skip(); ci.setReturnValue(Boolean.FALSE);")]
    return ref.generated(folder,GUARD,pairs)


def compile_probe(folder,reference,job):
    java=[*m.CORE]
    if job=="old57":
        java.extend([GUARD,ref.ref.JAVA])
        mixins=MIXINS
    elif job=="cases57":
        gate=ref.generated(folder,ref.GATE,[("private Gate55()","public static int skips;\n    private Gate55()")])
        java.extend([*m.PROBE,gate,instrument(folder,"Gate55")])
        mixins=["Access56",*MIXINS]
    else:
        java.extend(TEST)
        mixins=["Count57"]
        if job=="zero57":
            path=folder/"Guard55.java"
            path.write_text(ref.replace(m.guard(True),[("Gate55.skips++;","research.line.Probe57.skip();")]),
                            encoding="utf8",newline="\n")
            java.extend([path,ref.GATE])
            mixins.extend(m.MIXINS)
        if job=="bits57":
            java.append(instrument(folder,"Probe57"))
            mixins.extend(MIXINS)
    return ref.jar(folder,reference,java,mixins)


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources())
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        reference=build(tmp,"A")
        meta["jars"]={"A":lab.digest(reference)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            probe=compile_probe(folder,reference,job)
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                h.execute(Path(work),reference,probe,h.SNAP,1,3,job,out)
            if job=="old57":
                ref.check_reference(out/(job+".csv"))
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
