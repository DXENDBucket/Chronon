"""Trace actual executor admissions on the original I/O worker, with the full two-user experiment."""
from pathlib import Path
from unittest.mock import patch
import release297_runs as prior
import lane269_runs as lane
import scout256_runs as scout
from release297_runs import lab,base,pointer,modified

EXP=lab.ROOT/"experiments/301"
JAVA=EXP/"Handoff.java"
JOBS=["0BM","2BM"]
LOG=[*lane.prev.LOG,"lane"]


def sources():
    return prior.sources()|lane.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                         for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def instrument(paths,root):
    stage=prior.instrument(paths,root)
    with patch.object(scout,"instrument",lambda paths,root:paths):
        joined=lane.instrument(stage,root)
    return [*modified(joined,root,{"Scans.java":[
        ("long request,enter,storage","long issued,start,source,cost;long request,enter,storage"),
        ("s.request=now();","s.cost=Scope.cycles();s.request=now();"),
        ("s.io=thread();","s.io=thread();Handoff.stamp(s);"),
        ("s.returned=now();","s.returned=now();s.cost=Scope.cycles()-s.cost;"),
        ('exit,returned,io"', 'exit,returned,io,issued,start,source,cycles"'),
        ('+s.io);','+s.io+","+s.issued+","+s.start+","+s.source+","+s.cost);'),
        ('case "dwl.a(Ldcd;I)Z"', 'case "dwl.<init>(Ldws;Ljava/nio/file/Path;Z)V" -> 8;\n                    case "dwl.a(Ldcd;I)Z"'),
        ('if(k==0 && o.equals("dwl")', '''if(k==8 && o.equals("ad") && m.equals("h"))
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Handoff","attach",
                                "(Ljava/util/concurrent/Executor;)Ljava/util/concurrent/Executor;",false);
                        if(k==0 && o.equals("dwl")''')
        ]}),JAVA]


def gate(j):return False


def sample(home,out,j,port,args):
    with patch.object(prior.prior,"gate",gate):
        info=prior.sample(home,out,j,port,args)
    for key in LOG:base.record(home,out,j,key)
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
