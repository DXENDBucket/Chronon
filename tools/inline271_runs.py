"""Run the actual ChunkMap sorter mailbox on its submitting thread, with a #245 priority trace."""
from pathlib import Path
import shutil
from unittest.mock import patch
import repeat270_runs as prev
from repeat270_runs import base,lab
from packet268_runs import modified

EXP=lab.ROOT/"experiments/271"
TRACE=EXP.parent/"245/Dispatch.java"
JOBS=["0EM","1EM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (
        EXP/"Inline.java",EXP/"InlineTest.java",EXP/"Plan.md",EXP/"Correction.java",TRACE,Path(__file__))}


def trace(root):
    # #245 also links release epochs and FULL tokens. Keep only channel identities and priority here.
    s=TRACE.read_text(encoding="utf8")
    s=s.replace("Life.class","Dispatch.class").replace("Life.Node","Object")
    def sub(a,b):
        nonlocal s
        base.check(s.count(a)==1,"trace anchor "+a)
        s=s.replace(a,b)
    sub("full=k==0?Full.queue.get(r).id():0;","full=k==0?id:0;")
    sub("Life.step","phase()")
    sub("Life.zero","zero")
    sub("static int serial;","""static int serial,last;
    static final long zero=System.nanoTime();
    static int phase(){
        int t=Visit.tick;
        if(t==0 && last>0)t=1537;
        if(t<last)throw new IllegalStateException("phase");
        return last=t;
    }""")
    sub('mv.visitFieldInsn(GETFIELD,"aqn","chronon236",O);','')
    sub("n.id);","System.identityHashCode(n));")
    sub(" && w.holder.x==(int)key && w.holder.z==(int)(key>>>32)","")
    s=s.replace("w.holder.epoch","0")
    f=root/"Dispatch.java"
    f.write_text(s,encoding="utf8",newline="\n")
    return f


def build(paths,root,detailed):
    extra=[EXP/"Inline.java",EXP/"Correction.java"]
    install="Inline.setup(vm);vm.addTransformer(new Correction());"
    if detailed:
        extra.append(trace(root))
        install+="Dispatch.setup(vm);"
    return [*modified(prev.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Packet());","vm.addTransformer(new Packet());"+install)]}),*extra]


def instrument(paths,root):
    return build(paths,root,True)


def sample(home,out,j,port,args,*,detailed=True):
    class Trial(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dinline271="+str(int(j[0])%2==1).lower())
    with patch.object(base.b,"Server",Trial):
        info=prev.sample(home,out,j,port,args)
    if j[0]=="1":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    for key in (["inline","dispatch"] if detailed else ["inline"]):base.record(home,out,j,key)
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
