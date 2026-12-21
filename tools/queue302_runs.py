"""Observe the real predecessor chain on the I/O mailbox. No extra world query."""
from pathlib import Path
import turn301_runs as prior
from turn301_runs import lab,base,pointer,modified,gate

EXP=lab.ROOT/"experiments/302"
JAVA=EXP/"Handoff.java"
JOBS=["0BM"]
LOG=[*prior.LOG,"turns302"]


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def instrument(paths,root):
    stage=[f for f in prior.instrument(paths,root) if f.name!="Handoff.java"]
    return [*modified(stage,root,{"Scans.java":[
        ("long issued,start,source,cost;", "int seq,box;long queued;long issued,start,source,cost;"),
        ('start,source,cycles"', 'start,source,cycles,box,seq,queued"'),
        ('+s.cost);','+s.cost+","+s.box+","+s.seq+","+s.queued);'),
        ('public static void enter(Object visitor)', '''public static void queued(){
        Slot s=issuer.get();if(s!=null)s.queued=now();
    }
    public static void enter(Object visitor)'''),
        ('default -> -1;', '''case "dwl.b(Ldcd;)Lcom/mojang/datafixers/util/Either;" -> 9;
                    case "dwl.b(Ldcd;Lub;)Lcom/mojang/datafixers/util/Either;" -> 10;
                    case "dwl.b()V" -> 11;
                    case "dwl.a(Ldcd;Ldwl$a;)V" -> 12;
                    default -> -1;'''),
        ('switch(k){', '''if(k==4 || k>=9){
                            mv.visitLdcInsn(k==4?1:k-7);
                            if(k==11){mv.visitInsn(ICONST_0);mv.visitInsn(ICONST_0);}
                            else pos();
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Handoff","begin","(III)V",false);
                        }
                        switch(k){'''),
        ('if(k==4 && op==ARETURN)', '''if(k==3 && op==ARETURN)call("queued","()V");
                        if(((k==4 || k==9 || k==10) && op==ARETURN) || (k==11 && op==RETURN))
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Handoff","end","()V",false);
                        if(k==4 && op==ARETURN)''')
    ]}),JAVA]


def sample(home,out,j,port,args):
    info=prior.sample(home,out,j,port,args)
    base.record(home,out,j,"turns302")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
