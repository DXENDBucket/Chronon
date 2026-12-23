"""Trace the stock rearm chain with object identities and actual time gates, or disable that trace."""
import sys
from pathlib import Path
from unittest.mock import patch
import admission318_runs as prior
from admission318_runs import base,lab,modified,pointer
import factory318

EXP=lab.ROOT/"experiments/322"
JOBS=["0BM","1BM"]
TRACE=True

def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (EXP/"Callbacks.java",EXP/"CallbacksTest.java",EXP/"Plan.md",Path(__file__),Path(factory318.__file__))}

OBSERVE="""
    static final boolean witness=Boolean.getBoolean("witness322");
    int firstGate,firstScan;
    public static void scan(boolean allow) {
        if(here.firstScan<0)here.firstScan=allow?1:0;
    }
"""
HOOK="""
                        if(owner.equals("com/google/common/collect/Queues") && m.equals("newConcurrentLinkedQueue")
                            && d.equals("()Ljava/util/concurrent/ConcurrentLinkedQueue;"))
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Callbacks","select",
                                "(Ljava/util/concurrent/ConcurrentLinkedQueue;)Ljava/util/Queue;",false);
                        if(which==2 && owner.equals("java/util/function/BooleanSupplier") && tests==0){
                            mv.visitInsn(DUP);
                            mv.visitMethodInsn(INVOKESTATIC,SELF,"scan","(Z)V",false);
                        }
                        if(witness && which==4 && owner.equals("apz") && m.equals("h")) {
                            mv.visitInsn(DUP); load(1); mv.visitFieldInsn(GETFIELD,"aqn","chronon236",O);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Life","count","(Z"+O+")V",false);
                        }
"""
COUNT="""
    public static void count(boolean ok,Object arg) {
        if(ok)return;
        Node n=(Node)arg;
        if(n.polls++==0) {
            n.first=step;
            n.held=Lap.here.refs;
            n.inMap=n.pending;
            if(n.open<1)throw new IllegalStateException("no ticket");
        }
    }
    static void flush(Node n) {
        if(n.polls==0)return;
        if(n.first!=step)throw new IllegalStateException("crossed step");
        row("failed",n,n.polls,n.held,n.inMap?1:0);n.polls=0;
    }
"""

def instrument(paths,root):
    return [*modified(prior.instrument(paths,root),root,{
      "Lap.java":[
        ("    static void setup(",OBSERVE+"    static void setup("),
        ("        vm.addTransformer(new Lap());","        if(witness)Life.premain(vm);\n        vm.addTransformer(new Lap());"),
        ("        time=next;","        if(witness)Life.next(next-1);\n        time=next;"),
        ("k.initial=k.open;","k.firstGate=k.firstScan=-1;k.initial=k.open;"),
        ("Lap k=here;k.left=extra;","Lap k=here;k.left=extra;if(k.polls==0)k.firstGate=allow?1:0;"),
        ('Admission.mark("qClose",','Visit.event("quota322",k.world,k.firstScan,k.firstGate,(k.queue instanceof Callbacks?1:0)+(witness?2:0));Admission.mark("qClose",'),
        ("if(which==0)return base;",'if(which==0 && !(name.equals("aqb") && n.equals("<init>")))return base;'),
        ("                        super.visitMethodInsn(op,owner,m,d,face);","                        super.visitMethodInsn(op,owner,m,d,face);"+HOOK)
      ],
      "Life.java":[
        ("        int epoch,writes;","        int epoch,writes,polls,first,held;boolean inMap;"),
        ("    static void premain(",COUNT+"    static void premain("),
        ('                row("end",','                ledger.values().forEach(Life::flush);\n                row("end",'),
        ('        ledger.values().removeIf','        ledger.values().forEach(Life::flush);\n        ledger.values().removeIf'),
        ('        n.epoch++;','        flush(n);n.epoch++;'),
        ('        n.pending=false;\n        row("revive"','        flush(n);n.pending=false;\n        row("revive"'),
        ('        row("ready",','        flush(n);row("ready",'),
        ('        out.println(step+","+(System.nanoTime()-zero)+","+what+', '''        if(what.equals("channel") || what.equals("save") || what.equals("sample"))return;
        out.println(step+","+(System.nanoTime()-zero)+","+what+''')
      ],
      "Full.java":[(' && !"dwp".equals(name)','')]
    }),EXP/"Callbacks.java"]

def sample(home,out,j,port,args,trace=True):
    enabled=int(j[0])%2==1
    class Trial(base.b.Server):
        def __init__(self,*a):super().__init__(*a,"-Darray322="+str(enabled).lower(),
                                             "-Dwitness322="+str(trace).lower())
    with patch.object(base.b,"Server",Trial),patch.object(prior.prior.prev,"early",lambda _:True):
        info=prior.sample(home,out,j,port,args)
    if trace:base.record(home,out,j,"life236")
    return info

def run(module):
    if len(sys.argv)>1 and sys.argv[1]=="--stage":
        import argparse
        p=argparse.ArgumentParser()
        p.add_argument("--stage",type=Path,required=True)
        p.add_argument("cache",type=Path)
        p.add_argument("records",type=Path)
        p.add_argument("--port",type=int,required=True)
        a=p.parse_args()
        factory318.prepare(a.cache,a.records,a.stage.resolve(),module,a.port)
        return
    pointer.agent()
    base.collect(base.args(module.JOBS),module.JOBS,module.sources,module.instrument,module.sample)

if __name__=="__main__":run(sys.modules[__name__])
