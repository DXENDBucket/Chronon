"""Build a dedicated Demo 11. Retain the 11 unmodified API 10 modules and Demo 10 ledger."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import loader_factory as prior
from loader_factory import lab,check,modified,base

SRC=prior.SRC.parent/"cooperative"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/InsightTest.java"


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),*JAVA,TEST)}


def adapted(files,root):
    # Exact anchors in the pinned 1.21.1 host. No duplicated provider callbacks.
    edits={
        "Agent.java":[("jvm.addTransformer(new Agent());","jvm.addTransformer(new Agent());\n        Activity.premain(jvm);"),
                      ("start=System.nanoTime();","start=System.nanoTime();\n        Activity.begin();")],
        "Adapter.java":[("    void check() {","""    Object dimension() { return level; }
    boolean centerLoaded(Port p) { check(); return (boolean)call(loaded,level,p.center); }
    void check() {""")],
        "Engine.java":[("    private long last=-1;","    private long last=-1;\n    private final Insight monitor;"),
            ("        Arrays.fill(levels,-1);",
             "        monitor=Activity.enabled?new Insight(this):null;\n        Arrays.fill(levels,-1);"),
            ("        ports[p]=port;","        ports[p]=port;\n        if(monitor!=null) monitor.attach(p,d);"),
            ("        layout.detach(p);","        if(monitor!=null) monitor.detach(p,layout.dock(p));\n        layout.detach(p);"),
            ("        Dispatch.commands(root,this);",
             "        if(monitor!=null) monitor.commands(root);\n        Dispatch.commands(root,this);"),
            ('"West barrel + gold + east barrel.', '"inspect <port> <request> | West barrel + gold + east barrel.'),
            ("        long time=game.time();","        long time=game.time();\n        if(monitor!=null) monitor.activity.finish(time);"),
            ('            if(trace) System.out.println("LIVE move=',
             '            if(monitor!=null) monitor.record(time,i,state,in,out);\n            if(trace) System.out.println("LIVE move=')],
        "Ledger.java":[("final class Ledger {","final class Ledger {\n    Insight.Motor motor;"),
            ("            if(l.a+l.b+l.kiln+l.mill==0 || !links.connected(i,i)) continue;","""            if(l.a+l.b+l.kiln+l.mill==0) {
                if(motor!=null && l.x+l.y>=CAP) motor.set(time,i,"FULL");
                continue;
            }
            if(!links.connected(i,i)) {
                if(motor!=null) motor.set(time,i,"OFFLINE");
                continue;
            }"""),
            ("            if(finished!=0 || mill>=0 || kiln>=0) changes++;",
             """            if(motor!=null) motor.result(time,i,finished,mill,kiln,kind,l.kiln,grid.mode[i]);
            if(finished!=0 || mill>=0 || kiln>=0) changes++;""")]}
    return [*modified(files,root,edits),*JAVA]


def install(home,extra=None):
    home=home.resolve()
    def build(files,root):
        paths=adapted(files,root)
        return paths if extra is None else extra(paths,root)
    with patch.object(prior,"PROPS",prior.PROPS.replace("Factory / Twin Depot","Cooperative / Twin Depot")):
        prior.install(home,extra=build)
    script=home/"live.py"
    text=script.read_text(encoding="utf8")
    for old,new,n in [('lock["format"]==10','lock["format"]==11',1),("Chronon 10","Chronon 11",2),
                      ("default=25581","default=25582",1),("chronon dispatch 0  |","chronon inspect 0 1  |  chronon dispatch 0  |",1)]:
        check(text.count(old)==n,"launch "+old)
        text=text.replace(old,new)
    script.write_text(text,encoding="utf8",newline="\n")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        host=home/"chronon.jar"
        cp=os.pathsep.join(map(str,[host,tmp,home/"lib/*"]))
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
                        "-encoding","UTF-8","-cp",cp,"-d",tmp,TEST],check=True)
        subprocess.run([lab.BIN/"java","--add-exports",base.EXPORT,"-cp",cp,"chronon.live.InsightTest"],check=True)
    path=home/"install.json"
    lock=json.loads(path.read_text(encoding="utf8"))
    lock["format"]=11
    lock["files"]["live.py"]=lab.digest(script)
    path.write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
