"""Audit the actual gate outcomes and useful main-channel work during the feedback intervention."""
from pathlib import Path
import handoff246_runs as prev
from handoff246_runs import base,modified,lab

EXP=lab.ROOT/"experiments/249"
JAVA=EXP/"Budget.java"
JOBS="0BRM 0ARM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Life.java":[("Handoff.setup(jvm);","Handoff.setup(jvm);\n        Budget.setup(jvm);"),
                     ("Handoff.boundary(index);","Handoff.boundary(index);Budget.boundary(index);")],
        "Cover.java":[("key=(key^(key>>>30)", "Budget.position(key);\n        key=(key^(key>>>30)"),
                      ("if(Thread.currentThread()==main && active) values[id]++;",
                       "if(Thread.currentThread()==main && active) {values[id]++;if(id==5)Budget.simulated();}")],
        "Handoff.java":[("wanted=null;\n        if(audit)stats[arm]++;",
                         "Budget.before(r.target,start);\n        wanted=null;\n        if(audit)stats[arm]++;"),
                        ("stats[11]++;","if(arm>0)Budget.after(ok);\n            stats[11]++;")],
        "Dispatch.java":[("row(w.port,phase,", 'if("run".equals(phase))Budget.ran(w.port,w.id);\n            row(w.port,phase,')],
        "Retry.java":[("void decision(boolean yes,Object holder) {",
                       "void decision(boolean yes,Object holder) {\n        Budget.saw(yes,holder);")]
    }),JAVA]


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    for name in ("budget","turn","positions"):base.record(home,out,j,name)
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
