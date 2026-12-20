"""Audit an original CAS-won, exact-head-only sorter mailbox turn on the submitting thread."""
from pathlib import Path
import budget249_runs as prev
from budget249_runs import base,lab,modified,sample

EXP=lab.ROOT/"experiments/251"
JAVA=EXP/"Borrow.java"
JOBS=["0ARM","0BRM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def borrow(paths,root,audit=False):
    gate=next(p.read_text(encoding="utf8") for p in paths if p.name=="Handoff.java")
    begin=gate.index("            if(on) {")
    end=gate.index("            arm=r.done",begin)
    changes={"Handoff.java":[
        ("if(on || audit)jvm.addTransformer(new Handoff());",
         "if(on || audit)jvm.addTransformer(new Handoff());\n        Borrow.setup(jvm);"),
        ("if(sites.get()!=", "Borrow.boundary();\n            if(sites.get()!="),
        (gate[begin:end],""),
        (gate[gate.index("    static long spin("):gate.index("    public static void before")],"")
    ]}
    if audit:
        changes["Budget.java"]=[
            ("static long start,left;","static long start,left,entry,open,begin,finish;\n    static int route;"),
            ("start=stamp;", """start=stamp;
        entry=stamp-Life.zero;
        open=Borrow.opened-Life.zero;
        begin=Borrow.began==0?0:Borrow.began-Life.zero;
        finish=Borrow.ended==0?0:Borrow.ended-Life.zero;
        route=Borrow.choice;"""),
            ('extra,left,exit");','extra,left,exit,route,open,begin,finish,entry");'),
            ('0,0,0,0,0,0,0,0,0,0");','0,0,0,0,0,0,0,0,0,0,0,0,0,0,0");'),
            ('+left+","+end);','+left+","+end+","+route+","+open+","+begin+","+finish+","+entry);')]
    return [*modified(paths,root,changes),JAVA]


def instrument(paths,root):
    return borrow(prev.instrument(paths,root),root,True)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
