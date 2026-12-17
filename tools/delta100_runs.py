"""Specialize the exact nonempty push and pull as a single guarded turn, after the machine."""
import argparse
from pathlib import Path
from unittest.mock import patch

import dense99_runs as witness
import fuse97_runs as fast
from dense99_runs import lab,check,ref,d,view,plan,h

EXP=lab.ROOT/"experiments/100"
JAVA=[EXP/"Clock100.java",EXP/"Delta100.java",EXP/"Pipe100.java"]
JOBS=["0A100P","0A100C"]


def sources():
    return witness.sources() | fast.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),*JAVA)}


def term():
    return ref.replace(d.JAVA[0].read_text(encoding="utf8"),[
        ("bound=null;","bound=null; Delta100.bind(level,n);"),
        ("HopperBlockEntity.pushItemsTick(", "if (!Delta100.move(level,i,h,m)) HopperBlockEntity.pushItemsTick(")])


def bench():
    return ref.replace(witness.bench(),[
        ("Dense99.start();","Dense99.start(); Delta100.hits=0; Fuse97.reset();"),
        ("source_alias\\n","source_alias,hits\\n"),
        ("log.append('\\n');","log.append(',').append(Delta100.hits).append('\\n');"),
        ("check(Flow83.approve(w,pos,N));","check(Flow83.approve(w,pos,N)); Fuse97.bind(w);")])


def core(folder,enabled):
    files=fast.core(folder,enabled)
    epoch=folder/"Epoch67.java"
    code=ref.replace(epoch.read_text(encoding="utf8"),[
        ("if (finish && Flow83.commit(b))","Dense99.capture(b); if (finish && Flow83.commit(b))")])
    epoch.write_text(code,encoding="utf8",newline="\n")
    direct=folder/"Term95.java"
    direct.write_text(term(),encoding="utf8",newline="\n")
    return [*files,direct,witness.JAVA,*JAVA]


def run(out):
    with patch.object(fast.flow,"core",core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA[1:],*view.JAVA],
                     [*d.HOOKS,"Hopper96","Clock100"],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
