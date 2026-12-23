"""Keep the real time gate and trial queue. Only the reattachment representation changes."""
from pathlib import Path
from unittest.mock import patch
import admission318_runs as prev
from admission318_runs import lab,base,modified,pointer

EXP=lab.ROOT/"experiments/319"
JAVA=EXP/"Retry.java"
JOBS=prev.prior.JOBS

def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (JAVA,EXP/"RetryTest.java",Path(__file__),EXP/"Plan.md")}

REGISTER="""
    static final boolean fast=Boolean.getBoolean("retry319");
    int eligible,replaced;
    public static void register(CompletableFuture<Void> f,Runnable action,java.util.concurrent.Executor sink,
                                java.util.function.BiConsumer<Void,Throwable> log) {
        var k=here;
        boolean ok=k!=null && k.inside && k.failed && k.refs>0 && k.plain && !disabled && !detail
                && Thread.currentThread()==main && time>0 && time<=1536;
        if(ok)k.eligible++;
        if(Retry.submit(f,action,sink,log,ok && fast))k.replaced++;
    }
"""
REPLACE="""
                        if(which==3 && owner.equals("java/util/concurrent/CompletableFuture")){
                            if(m.equals("thenRunAsync"))return; // keep source, original lambda and executor
                            if(m.equals("whenComplete")){
                                mv.visitMethodInsn(INVOKESTATIC,SELF,"register","("+F+"Ljava/lang/Runnable;Ljava/util/concurrent/Executor;Ljava/util/function/BiConsumer;)V",false);
                                mv.visitInsn(ACONST_NULL); // only consumed by the original POP
                                return;
                            }
                        }
"""

def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Lap.java":[
        ("    static void setup(",REGISTER+"    static void setup("),
        ("k.initial=k.open;","k.eligible=k.replaced=0;k.initial=k.open;"),
        ('Admission.mark("qClose",','Visit.event("retry",k.world,k.eligible,k.replaced,fast?1:0);Admission.mark("qClose",'),
        ("                        super.visitMethodInsn(op,owner,m,d,face);",REPLACE+"                        super.visitMethodInsn(op,owner,m,d,face);")
    ]}),JAVA]

def sample(home,out,j,port,args):
    enabled=int(j[0])%2==1
    class Trial(base.b.Server):
        def __init__(self,*a):super().__init__(*a,"-Dretry319="+str(enabled).lower())
    # The original connection schedule, including the early batch flush, is common to both arms.
    with patch.object(base.b,"Server",Trial),patch.object(prev.prior.prev,"early",lambda _:True):
        return prev.sample(home,out,j,port,args)

if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
