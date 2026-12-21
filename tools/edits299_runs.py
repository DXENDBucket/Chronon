"""Two writes straddling the original batch send, before a delayed client replacement."""
from pathlib import Path
import shutil
from unittest.mock import patch
import release297_runs as prior
from release297_runs import lab,base,modified,pointer,gate,active

EXP=lab.ROOT/"experiments/299"
CLIENT=EXP/"Observe.java.in"
JAVA=EXP/"Edit.java"
JOBS=["0BM","1BM"]


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),EXP/"Plan.md",CLIENT,JAVA)}


def instrument(paths,root):
    stage=prior.instrument(paths,root)
    return [*modified(stage,root,{
        "Visit.java":[("if(cache==null)init(server);","Edit.server=server;if(cache==null)init(server);")],
        "Dispatch.java":[("emit(\"chance\",v,x,z,","Edit.before(x);emit(\"chance\",v,x,z,"),
                         ("if(changed && k==1", "if(changed && k==3)Edit.take(x,z);\n        if(changed && k==1"),
                         ("v.inPass=false;", "v.inPass=false;Edit.after();")]}),JAVA]


def observe(text):
    for a,b in [
        ("    static PrintWriter events;",CLIENT.read_text(encoding="utf8")+"\n    static PrintWriter events;"),
        ("vm.addTransformer(new Receive());","Observe.install(arg,vm);vm.addTransformer(new Receive());"),
        ("p[0]=x;p[1]=z;p[2]=1;","Observe.slow(x,z);p[0]=x;p[1]=z;p[2]=1;"),
        ("inspect(x,chunk);place(x);","inspect(x,chunk);Observe.received(x,chunk);place(x);")]:
        base.check(text.count(a)==1,"client "+a)
        text=text.replace(a,b)
    return text


def sample(home,out,j,port,args):
    editor=prior.prior.old.prev.editor
    with patch.object(prior.prior.old.prev,"editor",lambda *args:observe(editor(*args))):
        info=prior.sample(home,out,j,port,args)
    shutil.copyfile(home/"receive.csv.observe",home/"observe.csv")
    base.record(home,out,j,"observe")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
