"""Three 20 TPS strategies in a Latin square. No tick sprint. One snapshot and one workload."""
import argparse
import gzip
import json
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

import observe182_runs as prev
from observe182_runs import lab,check,qa,build

EXP=lab.ROOT/"experiments/183"
TRIAL=EXP/"Trial.java"
HINT=EXP/"Hint.java"
JOBS=[str(i)+arm for i,order in enumerate(("RSA","SAR","ARS")) for arm in order]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (TRIAL,HINT,Path(__file__))}


def adapted(folder):
    paths=[]
    for file in build.JAVA:
        if file.name=="Trial.java":
            paths.extend((TRIAL,HINT))
        elif file.name in ("Adapter.java","Engine.java"):
            src=file.read_text(encoding="utf8")
            mods=[
               ("Object out,Object signal)","Object out,Object signal,Hint hint)"),
               ("make(pos,x+2,y,z));","make(pos,x+2,y,z),new Hint());"),
               ("    long reads,shortcuts;",'    final boolean adaptive=Boolean.getBoolean("chronon.adapt");\n    long reads,shortcuts;'),
               ("if (fast && box.getClass()", "if (fast && (!adaptive || p.hint.checkEmpty()) && box.getClass()"),
               ("            shortcuts++;","            if(adaptive) p.hint.observe(false);\n            shortcuts++;"),
               ("        for(int i=0;i<27;i++) {\n            int have=count(box,i,cobble);",
                """        boolean any=false;
        for(int i=0;i<27;i++) {
            int have=count(box,i,cobble);
            if (have!=0) any=true;"""),
               ("            b.take(id);","            if(adaptive) p.hint.observe(true);\n            b.take(id);"),
               ("        return 0;\n    }\n    int give", "        if(adaptive) p.hint.observe(any);\n        return 0;\n    }\n    int give")
            ] if file.name=="Adapter.java" else [('game.fast?"empty":"scan"','game.adaptive?"adapt":game.fast?"empty":"scan"')]
            for old,new in mods:
                check(src.count(old)==1,"patch "+old)
                src=src.replace(old,new)
            path=folder/file.name
            path.write_text(src,encoding="utf8",newline="\n")
            paths.append(path)
        else: paths.append(file)
    return paths


def sample(home,out,j,port):
    opts=["-Dchronon.capture=true","-Dchronon.qa.trial=true","-Xlog:gc:file=trial-gc.log:uptimenanos,tags"]
    if j[-1]=="R": opts.append("-Dchronon.scan=true")
    if j[-1]=="A": opts.append("-Dchronon.adapt=true")
    with qa.Server(home,port,"trial",*opts) as s:
        s.sync("chronon trial")
        s.wait("LIVE complete ",timeout=175)
        s.sync("save-all flush")
    log=s.read()
    check(all(x not in log for x in ("joined the game","left the game","Sprint completed")),"environment")
    clean=re.findall(r"(?:LIVE (?:ready |complete |module=|tickHook=)|All dimensions are saved)[^\r\n]*",log)
    (out/(j+".txt")).write_text("\n".join(clean)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"live.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        paths=adapted(Path(tmp))
        manifest=sources()
        with patch.object(build,"JAVA",paths),patch.multiple(prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
