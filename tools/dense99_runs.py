"""What does NeoForge actually do for this non-vanilla machine? Observe a successful push."""
import argparse
from pathlib import Path
from unittest.mock import patch
import view96_runs as view
from view96_runs import lab,ref,check,d,h
from fuse97_runs import flow

EXP=lab.ROOT/"experiments/99"
JAVA=EXP/"Dense99.java"
JOBS=["0A99P"]
plan=view.plan


def sources():
    return view.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (Path(__file__),JAVA)}


def bench():
    return ref.replace(view.bench(),[
        ("checksum\\n","checksum,target,source,marks,inventory,path,prior,from,pipe_alias,source_alias\\n"),
        ("active=true;","active=true; Dense99.start();"),
        ("log.append('\\n');","for (long x:Dense99.after()) log.append(',').append(x); log.append('\\n');")])


def core(folder,enabled):
    file=folder/"Epoch67.java"
    code=ref.replace(flow.generated(enabled),[
        ("if (finish && Flow83.commit(b))","Dense99.capture(b); if (finish && Flow83.commit(b))")])
    file.write_text(code,encoding="utf8",newline="\n")
    return [*flow.e.CORE[:-1],file,flow.FLOW,JAVA]


def run(out):
    with patch.object(flow,"core",core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA,*view.JAVA],[*d.HOOKS,"Hopper96"],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
