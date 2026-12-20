"""Fixed-cadence first visits, revisits, disk-only terrain and paid residency."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import player242_runs as prev
from player242_runs import base,lab,modified
from loader_remote import base as build

EXP=lab.ROOT/"experiments/255"
VISIT=EXP/"Visit.java"
CLIENT=EXP/"Receive.java"
QUIET=EXP.parent/"247/Quiet.java"
JOBS=["0FM","0DM","0HM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),VISIT,CLIENT,QUIET,EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified([*prev.instrument(paths,root),QUIET],root,{
        "Agent.java":[("PlayerWait.premain(jvm);","PlayerWait.premain(jvm);\n        Visit.premain(jvm);"),
                      ("        Probe.end(engine,start,mid,end);","        Quiet.after(Loop.index);\n        Probe.end(engine,start,mid,end);")],
        "Quiet.java":[('''if(turn==0)Handoff.boundary(0);
        if(Handoff.disabled || Handoff.audit)throw new IllegalStateException("unsafe handoff");''',
                       "Visit.tail(turn);")],
        "Loop.java":[("PlayerWait.step(index);","PlayerWait.step(index);Visit.step(index);")],
        "PlayerWait.java":[("inside=true;","inside=true;Visit.atPlayer(a,b);"),
                         ("xs[depth]=a;", "Visit.push(a,b,c,want);xs[depth]=a;"),
                         ("if(main==Thread.currentThread() && inside && --depth<0)",
                          "if(main==Thread.currentThread() && inside)Visit.pop();\n        if(main==Thread.currentThread() && inside && --depth<0)")],
        "Pace.java":[("if(islands==0 || index<128","Visit.control(server,index);\n        if(islands==0 || index<128"),
                     ("int interval=32>>(index/128);","int interval=index<384?16:32>>(index/128);"),
                     ("if(index%interval!=0) return;","if(index%interval!=0 && !(index<512 && index>=384 && index%16==2)) return;"),
                     ('        command.invoke(manager.', '        Visit.state(x>>4);\n        Visit.event("order",x>>4,index+1,0,0);\n        command.invoke(manager.'),
                     ("targets[index]=x;",'Visit.event("applied",x>>4,index+1,0,0);\n        targets[index]=x;')]
    }),VISIT]


def client_agent(home):
    jar=home/"receive.jar"
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.EXPORT,
                       "-d",tmp,CLIENT],check=True)
        build.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.visit.Receive\r\n\r\n"})
    return jar


def terrain(home,out,j):
    # Preserve the original paid factory. Only previously absent terrain regions are overlaid.
    donor=home.parent.parent/"terrain"
    where=home/"world/region"
    if j=="0FM":
        donor.mkdir(exist_ok=True)
        for x in range(1,8):
            for z in (-1,0):
                name=f"r.{x}.{z}.mca"
                target=donor/name
                if target.exists():base.check(lab.digest(target)==lab.digest(where/name),"stale donor")
                else:shutil.copyfile(where/name,target)
    if j[1]=="D":
        base.check(donor.exists() and lab.manifest(donor)==json.loads((out/"0FM-terrain.json").read_text()),"donor")
        for path in donor.iterdir():
            base.check(not (where/path.name).exists(),"overlay collision")
            shutil.copyfile(path,where/path.name)
    if j[1] in "FD":
        (out/(j+"-terrain.json")).write_text(json.dumps(lab.manifest(donor),sort_keys=True,indent=2)+"\n",
                                              encoding="ascii",newline="\n")


def sample(home,out,j,port,args):
    runtime=base.online.client.runtime
    jar=client_agent(home)
    def attach(folder,*params):
        cmd,info=runtime(folder,*params)
        if folder.name=="ChrononTwo":
            opt=subprocess.list2cmdline(["--add-exports="+build.EXPORT,
                  "-javaagent:"+str(jar)+"="+str(home/"receive.csv")])
            cmd=cmd.replace("-Xmx2G","-Xmx2G "+opt)
        return cmd,info

    class Trial(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dvisit255="+j[1])
        def wait(self,key,*params,**kwargs):
            result=super().wait(key,*params,**kwargs)
            if key=="LIVE measured 768":super().wait("QUIET tail 768",timeout=150)
            return result

    if j[1]=="D":terrain(home,out,j)
    with patch.object(base.b,"Server",Trial),patch.object(base.online.client,"runtime",attach),\
            patch.dict(prev.prev.ISLANDS,{j[1]:8}):
        info=prev.sample(home,out,j,port,args)
    if j=="0FM":terrain(home,out,j)
    for key in ("visit","receive","tail247"):base.record(home,out,j,key)
    (out/(j+"-agent.txt")).write_text(lab.digest(jar)+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
