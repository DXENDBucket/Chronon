"""Diagnose the first and subsequent server broadcasts with JFR interval evidence."""
import argparse
import gzip
from pathlib import Path
import re
from unittest.mock import patch
import phase200_runs as phase
from phase200_runs import lab,prev,check,base

EXP=lab.ROOT/"experiments/205"
EVENTS=EXP/"Events.java"
JOBS=["0S","0P","1S","2S"]


def sources():
    return phase.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (EVENTS,Path(__file__))}


def install(home):
    original=phase.modified
    def extra(paths,root,changes):
        if "Probe.java" in changes:
            changes["Agent.java"].append(("Scope.premain(args,jvm);","Events.open();\n        Scope.premain(args,jvm);"))
            changes["Probe.java"]+=[
                ("new long[768]",'new long[Integer.getInteger("length205",768)]'),
                ("        cycleStart=Scope.cycles();","        Events.start();\n        cycleStart=Scope.cycles();"),
                ("        if(n==rows.length || n==0","        Events.end();\n        if(n==rows.length || n==0"),
                ('            System.out.println("LIVE measured','            Events.dump();\n            System.out.println("LIVE measured')]
            paths=[EVENTS,*paths]
        return original(paths,root,changes)
    with patch.object(phase,"modified",extra):
        return phase.install(home)


def sample(home,out,j,port):
    sprint=j.endswith("S")
    length=2560 if sprint else 768
    with phase.raw_server(home,port,"trial","-Xlog:gc:file=trial-gc.log:uptimenanos,tags",
            "-Dscope=true","-Devents205=true",f"-Dlength205={length}") as s:
        s.sync(*(["tick sprint 2800t"] if sprint else []),prev.OPEN)
        s.wait("LIVE measured "+str(length),timeout=140)
        if sprint: s.wait("Sprint completed")
        s.sync("chronon","save-all flush")
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |measured |reply )|Sprint completed|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    for src,ext in (("factory",".csv.gz"),("intervals","-jfr.csv.gz")):
        (out/(j+ext)).write_bytes(gzip.compress((home/(src+".csv")).read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    base.legacy.shared.snapshot(home/"world",out,j)


def run(out,port):
    with patch.multiple(prev,install=install,sample=sample,JOBS=JOBS,sources=sources):
        prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25582)
    args=p.parse_args()
    run(args.output,args.port)
