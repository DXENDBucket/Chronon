"""Test reentry between the instance dirty call and the static mark at hopper success."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import flow83_runs as d
from flow83_runs import lab,base,check,ref,c,e

EXP=lab.ROOT/"experiments/86"
HOOK=EXP/"Success86.java"
TRIP=EXP/"Trip86.java"
JOBS=["ref86","fast86","bad86"]


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (HOOK,TRIP,Path(__file__))}


def observer():
    return ref.replace(d.OBS.read_text(encoding="utf8"),[
        ("static boolean collecting","static boolean armed;\n    static boolean collecting"),
        ("collecting = true;", "armed = t == 16;\n        collecting = true;"),
        ("static void place(", """public static void trip(HopperBlockEntity hopper) {
        if (armed && collecting && H.equals(hopper.getBlockPos()) && observedWorld==hopper.getLevel()) {
            armed=false;
            place(observedWorld,H.east(),SENSOR.get());
        }
    }

    static void place("""),
        ("int t = age - 40;", """if (armed) throw new AssertionError("lost trigger");
        int t = age - 40;""")])


def hashes():
    return d.hashes() | {"probe":hashlib.sha256(observer().encode()).hexdigest()}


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
            src=folder/"Observer83.java"
            src.write_text(observer(),encoding="utf8",newline="\n")
            hooks=[x for x in e.MIXINS if not (x=="Watch67" and job=="bad86")]
            java=[spy,src,TRIP,d.COOL,c.CLOSED,*d.core(folder,True)]
            if job!="ref86":
                java.append(HOOK)
                hooks.append("Success86")
            probe=ref.jar(folder,a,java,["Spy60","Cool65","Trip86",*hooks])
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
