"""Apply an unused opportunity at the first observed eligible centre. No change to queue selection."""
from pathlib import Path
from unittest.mock import patch
import shutil
import dispatch295_runs as old
from dispatch295_runs import base,lab,modified,pointer

EXP=lab.ROOT/"experiments/296"
JAVA=EXP/"Echo.java"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 7BM 6BM 8BM 9BM".split()


def sources():
    return old.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(old.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Dispatch());","vm.addTransformer(new Dispatch());vm.addTransformer(new Echo());")]}),JAVA]


def gate(j):return j[0] not in "67"


def active(j):return int(j[0])%2==1


def slow(j):return j[0] in "89"


def stalled(text):
    for a,b in [
        ("    static PrintWriter events;", "    static PrintWriter events,lag;"),
        ("events.println(\"epoch,x,z,accepted\");",'''events.println("epoch,x,z,accepted");
        lag=new PrintWriter(new FileWriter(arg+".lag"),true);
        lag.println("x,start,end");'''),
        ("var p=current.get();\n        if(p[2]!=0)", """var p=current.get();
        if(x>=32 && x<=224 && x%32==0 && z==0 && used[224/32]>=2){
            long start=System.nanoTime();
            long left=75000000L;
            while(left>0){
                java.util.concurrent.locks.LockSupport.parkNanos(left);
                left=75000000L-(System.nanoTime()-start);
            }
            lag.println(x+","+start+","+System.nanoTime());
        }
        if(p[2]!=0)""")]:
        base.check(text.count(a)==1,"slow receiver anchor")
        text=text.replace(a,b)
    return text


def sample(home,out,j,port,args):
    editor=old.prev.editor
    with patch.object(old.prev,"editor",lambda *args:stalled(editor(*args)) if slow(j) else editor(*args)):
        info=old.capture(home,out,j,port,args,gate(j),active(j))
    if slow(j):
        shutil.copyfile(home/"receive.csv.lag",home/"lag.csv")
    else:
        (home/"lag.csv").write_text("x,start,end\n",encoding="ascii")
    base.record(home,out,j,"lag")
    if j[0] in "67":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
