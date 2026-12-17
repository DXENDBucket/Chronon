"""Share the next seven progress/cooldown values. Write the real fields in their actual turn."""
import argparse
from pathlib import Path
from unittest.mock import patch
import delta100_runs as delta
from delta100_runs import lab,check,d,view,plan,ref,fast,h

EXP=lab.ROOT/"experiments/103"
JAVA=[EXP/"Phase103.java",EXP/"Expose103.java"]
HOOKS=["Expose103","Cool103"]
JOBS=["0A103P","0A103C"]


def sources():
    return delta.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                              for p in (Path(__file__),*JAVA)}


def generated(folder):
    direct=folder/"Term95.java"
    transfer=folder/"Delta100.java"
    guard=ref.replace(delta.term(),[
        ("bound=null;", "bound=null; Phase103.due=0;"),
        ("for (int i=0;i<n;i++) {\n            var m=machines[i];\n            var h=hoppers[i];\n            if (m.isRemoved())",
         """if (Phase103.advance(level,n)) return Collections.emptyIterator();
        for (int i=0;i<n;i++) {
            var m=machines[i];
            var h=hoppers[i];
            if (m.isRemoved())"""),
        ("        return Collections.emptyIterator();","        Phase103.admit(n);\n        return Collections.emptyIterator();")])
    code=ref.replace(delta.JAVA[1].read_text(encoding="utf8"),[
        ("m.setItem(0,h.removeItem(0,1));",
         "Phase103.internal=true;\n        try { m.setItem(0,h.removeItem(0,1)); }\n        finally { Phase103.internal=false; }")])
    direct.write_text(guard,encoding="utf8",newline="\n")
    transfer.write_text(code,encoding="utf8",newline="\n")
    return [direct,transfer,*JAVA,delta.JAVA[0],delta.JAVA[2]]


def bench():
    code=view.bench().replace("step==16","step==32").replace("step==19","step==35")
    return ref.replace(code,[
        ("checksum\\n","checksum,hits,bulk\\n"),
        ("total,hash}","total,hash,Delta100.hits,Phase103.bulk}"),
        ("active=false;","active=false; Phase103.audit=true;"),
        ("if (++step==41)", "Phase103.audit=false;\n        if (++step==41)"),
        ("active=true;","active=true; Phase103.bulk=Delta100.hits=0; Fuse97.reset();"),
        ("check(Flow83.approve(w,pos,N));","check(Flow83.approve(w,pos,N)); Fuse97.bind(w);"),
        ("before++;","""before++;
        if (step==16 && i==1) {
            var exposed=machines[0].getItem(0);
            check(exposed.getCount()==1);
            in[0].setItem(1,exposed.split(1));
        }""")])


def core(folder,enabled):
    return [*fast.core(folder,enabled),*generated(folder)]


def run(out):
    with patch.object(fast.flow,"core",core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA[1:],*view.JAVA],
                     [*d.HOOKS,"Hopper96","Clock100",*HOOKS],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
