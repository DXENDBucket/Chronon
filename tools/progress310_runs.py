"""Evaluate an in-order, connection-local feedback channel alongside the vanilla sender."""
from pathlib import Path
from unittest.mock import patch
import shutil
import first307_runs as prev
from first307_runs import base,lab,modified,pointer,prior,gate,JOBS

EXP=lab.ROOT/"experiments/310"
JAVA=[EXP/x for x in ("Prefix.java","Frontier.java")]
TRACE=EXP/"Transit.java.in"
HEADER="event,id,x,ns,epoch,thread,cpu,process,cost\n"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (*JAVA,TRACE,Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Correction.java":[("void position(double target,int id,double first)","void position(double target,int id,double first,Object listener)"),
          ('            Visit.event("position"', '            Frontier.issued(listener,id);\n        if(Visit.tick>0 && Visit.tick<=1536 && target!=12.5)\n            Visit.event("position"'),
          ('mv.visitMethodInsn(INVOKESTATIC,SELF,"position","(DID)V"', 'mv.visitVarInsn(ALOAD,0);mv.visitMethodInsn(INVOKESTATIC,SELF,"position","(DIDLjava/lang/Object;)V"')],
        "Arrival.java":[("if(k==4)return;",'''if(k==4)return;
                        if(k==1){
                            mv.visitVarInsn(ALOAD,0);
                            mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"agk","b","()I",false);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Frontier","received","(Ljava/lang/Object;I)V",false);
                        }''')],
        "Visit.java":[('event(kind==0?"publish"', 'if(kind==1 && cx>0)Frontier.centre();\n        event(kind==0?"publish"')],
        "Dispatch.java":[('emit(k==2?"feedback"','if(k==0)Frontier.sample(v.id);\n        emit(k==2?"feedback"')]
    }),*JAVA]


def detailed(j):return j[0] not in "2367"
def slow(j):return j[0] in "6789"


def client(text,j):
    if not detailed(j):return text
    for a,b in [
        ("    static PrintWriter events;",TRACE.read_text(encoding="utf8")+"\n    static PrintWriter events;"),
        ('Intent.init(arg+".intent");','Transit.setup(arg,vm);Intent.init(arg+".intent");'),
        ("if(p[2]!=0)",'if(z==0)Transit.at("enter",x,0);\n        if(p[2]!=0)'),
        ("events.println((t.getEpochSecond()", "long cost=System.nanoTime();events.println((t.getEpochSecond()"),
        ("if(chunk!=null){Layer.verify", 'Transit.at("replaced",x,System.nanoTime()-cost);if(chunk!=null){Layer.verify'),
        ("view.println(x+", "long beganLog=System.nanoTime();view.println(x+"),
        ('+mask);','+mask);Transit.at("view",x,System.nanoTime()-beganLog);')]:
        base.check(text.count(a)==1,"client edit "+a)
        text=text.replace(a,b)
    if j[0] in "45":
        for key,suffix in (("view",'+".view"'),("events",""),("actions",'+".actions"')):
            src=key+'=new PrintWriter(new FileWriter(arg'+suffix+'),true);'
            base.check(text.count(src)==1,"buffer "+key)
            text=text.replace(src,key+'=new PrintWriter(new BufferedWriter(new FileWriter(arg'+suffix+'),65536));'+
                              'Runtime.getRuntime().addShutdownHook(new Thread('+key+'::close));')
    return text


def sample(home,out,j,port,args):
    driver=prior.prior.old.prev
    capture=prior.prior.old.capture
    editor=driver.editor
    stalled=prior.prior.stalled
    def edit(*a):
        original=prev.driving(editor(*a))
        if slow(j):original=stalled(original).replace("used[224/32]>=2","Intent.visit>15")
        return client(original,j)
    with patch.object(driver,"editor",edit),patch.object(prior.prior,"slow",slow),patch.object(
            prior.prior,"stalled",lambda s:s),patch.object(prior.prior,"gate",gate),patch.object(
            prior.prior.old,"capture",lambda *a:capture(*a,("-Dholes304=B",))):
        info=prior.sample(home,out,j,port,args)
    if j[0] in "89":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    if detailed(j):shutil.copyfile(home/"receive.csv.transit",home/"transit.csv")
    else:(home/"transit.csv").write_text(HEADER,encoding="ascii")
    shutil.copyfile(home/"receive.csv.intent",home/"intent.csv")
    for k in ("intent","holes","transit"):base.record(home,out,j,k)
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
