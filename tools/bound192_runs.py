"""Measure public production calls on the 189 I trace with the observer path held fixed."""
import argparse
from pathlib import Path
import tempfile
from unittest.mock import patch

import dirty189_runs as base
from dirty189_runs import lab,build,check,prev,direct

EXP=lab.ROOT/"experiments/192"
TEMPLATE=EXP/"Calls.java.in"
JOBS=[str(i)+arm for i,order in enumerate(("AB","BA","AB")) for arm in order]


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (TEMPLATE,Path(__file__))}


def modified(paths,folder,changes):
    seen=set()
    result=[]
    for f in paths:
        if f.name not in changes:
            result.append(f)
            continue
        text=f.read_text(encoding="utf8")
        seen.add(f.name)
        for a,b in changes[f.name]:
            check(text.count(a)==1,"source anchor "+a)
            text=text.replace(a,b)
        dst=folder/f.name
        dst.write_text(text,encoding="utf8",newline="\n")
        result.append(dst)
    check(seen==changes.keys(),"source set")
    return result


def adapted(folder):
    methods=direct.generate(TEMPLATE.read_text(encoding="utf8"),
                            dict(x.split("=",1) for x in build.names().decode("ascii").splitlines()))
    return modified(base.adapted(folder),folder,{
        "Reader.java":[("    static Reader create", """    Object resolve(Object world,Object address);
    boolean hold(Object world,Object address);
    boolean allowed(Object obj);
    int count(Object box,int slot,Object expected);
    void write(Object box,int slot,Object kind,int amount);
    void publish(Object storage,Object resource,int[] data);
    long time(Object world);

    static Reader create""")],
        "BarrelReader.java":[("    @Override public int units",methods+"\n    @Override public int units")],
        "Adapter.java":[
            ("    long reads,shortcuts;", """    final boolean bound=Boolean.getBoolean("chronon.bound");
    long reads,shortcuts,lookups,sets,holds,imageBytes;"""),
            ("check(); return (long)call(time,level);","check(); return bound?direct.time(level):(long)call(time,level);"),
            ("        Object tag=make(tagConstructor);", """        int[] image=b.image();
        imageBytes+=4L*image.length;
        if(bound) {
            direct.publish(storage,resource,image);
            return;
        }
        Object tag=make(tagConstructor);"""),
            ('call(arrayOut,tag,"ledger",b.image());','call(arrayOut,tag,"ledger",image);'),
            ("    private Object object(Object p) {","""    private Object object(Object p) {
        lookups++;
        if(bound) return direct.resolve(level,p);"""),
            ("    boolean hold(Port p) {","""    boolean hold(Port p) {
        holds++;
        if(bound) return direct.hold(level,p.center);"""),
            ("        reads++;","        reads++;\n        if(bound) return direct.count(box,slot,expected);"),
            ("return barrel.isInstance(o)","return bound?direct.allowed(o):barrel.isInstance(o)"),
            ("        call(write,box,slot,make(stack,kind,value));","""        sets++;
        if(bound) direct.write(box,slot,kind,value);
        else call(write,box,slot,make(stack,kind,value));"""),
            ("        reads+=27;","        lookups++;\n        reads+=27;")],
        "Engine.java":[("        game.reads=game.shortcuts=0;", """        game.reads=game.shortcuts=0;
        game.lookups=game.sets=game.holds=game.imageBytes=0;""")],
        "Agent.java":[("edits,intermediate\\n","edits,intermediate,bound,lookups,sets,holds,image_B\\n"),
            ("append(e.trial.intermediate).append('\\n');","""append(e.trial.intermediate).append(',')
            .append(e.game.bound?1:0).append(',').append(e.game.lookups).append(',')
            .append(e.game.sets).append(',').append(e.game.holds).append(',')
            .append(e.game.imageBytes).append('\\n');""")]})


def sample(home,out,j,port):
    server=prev.qa.Server
    def arm(*args):
        return server(*args,"-Dchronon.viewer=I","-Dchronon.bound="+str(j[-1]=="B").lower())
    with patch.object(prev.qa,"Server",arm):
        direct.base.sample(home,out,j,port)


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        with patch.object(build,"JAVA",adapted(Path(tmp))),patch.multiple(
                prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
