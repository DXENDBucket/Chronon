"""One eligible centre per extra pass. Actual position transitions drive both client arms."""
from pathlib import Path
import shutil
from unittest.mock import patch
import bypass304_runs as prev
from bypass304_runs import prior,base,lab,pointer,modified,gate

EXP=lab.ROOT/"experiments/307"
JAVA=EXP/"Arrival.java"
TEMPLATE=EXP/"Intent.java.in"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 6BM 7BM 8BM 9BM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,TEMPLATE,Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Release());","vm.addTransformer(new Release());vm.addTransformer(new Arrival());")],
        "Correction.java":[("Visit.tick<257 && target","Visit.tick<=1536 && target")],
        "Vertical.java":[("Visit.tick<257","Visit.tick<=400")]}),JAVA]


def driving(text):
    for a,b in [
        ("static final int[] used=new int[8];",TEMPLATE.read_text(encoding="utf8")),
        ('if(x<=0 || used[x/32]>=2)return;', 'if(x<=0)return;'),
        ('int z=3+used[x/32]++;','int z=Intent.decide(x);if(z==0)return;'),
        ('public static void pos(int seq,double px,double y){',
         'public static void pos(int seq,double px,double y){Intent.moved(seq,px);'),
        ('public static void send(Object msg){','public static void send(Object msg){Intent.out(msg);'),
        ('actions=new PrintWriter(', 'Intent.init(arg+".intent");actions=new PrintWriter(')]:
        base.check(text.count(a)==1,"intent source "+a)
        text=text.replace(a,b)
    return text


def sample(home,out,j,port,args):
    driver=prior.prior.old.prev
    capture=prior.prior.old.capture
    editor=driver.editor
    def observe(*a):
        return capture(*a,("-Dholes304="+("E" if j[0] in "67" else "B"),))
    stalled=prior.prior.stalled
    def slow(text):
        s=stalled(text)
        base.check(s.count("used[224/32]>=2")==1,"lag trigger")
        return s.replace("used[224/32]>=2","Intent.visit>15")
    with patch.object(driver,"editor",lambda *a:driving(editor(*a))),patch.object(
            prior.prior,"gate",gate),patch.object(prior.prior,"stalled",slow),patch.object(
            prior.prior.old,"capture",observe):
        info=prior.sample(home,out,j,port,args)
    if j[0] in "89":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    shutil.copyfile(home/"receive.csv.intent",home/"intent.csv")
    for k in ("intent","holes"):base.record(home,out,j,k)
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
