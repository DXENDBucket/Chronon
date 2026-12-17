"""Independent contiguous phases with a conservative cross-group invalidation barrier."""
import argparse
from pathlib import Path
from unittest.mock import patch

import era105_runs as era
from era105_runs import d,orbit,lab,ref,view,fast,plan,h,check

EXP=lab.ROOT/"experiments/113"
JAVA=EXP/"Phase103.java"


def sources():
    return era.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),JAVA)}


def generated(folder):
    direct,transfer,_,*others=orbit.generated(folder)
    code=ref.replace(direct.read_text(encoding="utf8"),[
        ("Phase103.due=0;","Phase103.attach(n);"),
        ("if (Phase103.advance(level,n)) return Collections.emptyIterator();\n        for (int i=0;i<n;i++) {",
         """Phase103.blocked=false;
        for (int i=0;i<n;i++) {
            if (i%Phase103.WIDTH==0 && Phase103.advance(level,i)) {
                i+=Phase103.WIDTH-1;
                continue;
            }"""),
        ("        }\n        Phase103.admit(n);",
         "            if ((i+1)%Phase103.WIDTH==0) Phase103.admit(i);\n        }")])
    direct.write_text(code,encoding="utf8",newline="\n")
    return [direct,transfer,JAVA,*others]


def bench():
    return ref.replace(orbit.bench(),[
        ("Term95.attach(w,N);","{ Term95.attach(w,N); "+era.BIND.replace("live","N")+" }"),
        ("check(Flow83.approve(w,pos,N));",
         """for (int i=512;i<N;i++) ((Pipe100)(Object)hoppers[i]).chronon$step(w.getGameTime(),2);
        check(Flow83.approve(w,pos,N));"""),
        ("var exposed=machines[0].getItem(0);","seen=machines[512].progress();\n            var exposed=machines[512].getItem(0);"),
        ("in[0].setItem(1,exposed.split(1));","in[512].setItem(1,machines[512].removeItem(0,1));"),
        ("static int age,","static int seen;\n    static int age,"),
        ("active=true;","active=true; seen=-1;"),
        ("hits,bulk\\n","hits,bulk,seen,later,remaining\\n"),
        ("Delta100.hits,Phase103.bulk}","Delta100.hits,Phase103.bulk,seen,machines[512].progress(),machines[512].getItem(0).getCount()}")])


JOBS=["0A113P","0A113C"]


def core(folder,enabled):
    return [*fast.core(folder,enabled),*generated(folder)]


def run(out):
    with patch.object(fast.flow,"core",core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA[1:],*view.JAVA,*era.JAVA],
                     [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105"],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
