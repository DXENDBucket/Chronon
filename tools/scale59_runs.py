"""Increase the number of fully productive physical lines in a forced 4x4 chunk square."""
import argparse
from functools import lru_cache
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
from unittest.mock import patch

import deploy58_runs as d
from deploy58_runs import base,lab,check,h,ref

EXP=lab.ROOT/"experiments/59"
PRESSURE=EXP/"Pressure59.java"
SIZES=(4096,8192,16384,24576,32768,49152,61440)
JOBS=[f"{i}A59P" for i in range(3)]


def plan(job):
    return [(f"n{n}",n,64,184) for n in SIZES]


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (PRESSURE,Path(__file__))}


def generate():
    code=h.host.JAVA[0].read_text(encoding="utf8")
    return ref.replace(code,[
        ("static final int N=4096;","static final int N=61440;\n    static int live;"),
        ("for (int i=0;i<N;i++) {\n            BlockPos p=pos[i]=new BlockPos(1+4*(i%16),5+5*(i/256),1+4*(i/16%16));",
         """epoch=System.nanoTime();
    }

    static void grow(ServerLevel level) {
        check(phase.n>live && phase.n<=N,"scale");
        for (int i=live;i<phase.n;i++) {
            BlockPos p=pos[i]=new BlockPos(2*(i%32),5+5*(i/1024),2*(i/32%32));"""),
        ("epoch=System.nanoTime();\n    }\n\n    static boolean selected(int i) { return (i*1597%N)<phase.n; }",
         "live=phase.n;\n    }\n\n    static boolean selected(int i) { return i<live; }"),
        ("static void setup() {","static void setup(ServerLevel level) {"),
        ("phase=plan.remove();","phase=plan.remove();\n        grow(level);"),
        ("if (phase==null) setup();","""if (phase==null) setup(server.overworld());
        if (step==0 || step>=64 && (step-64)%40==0) Pressure59.reset();"""),
        ("if (phase.n>0 && !feed()) for (int i=0;i<N;i++)","if (phase.n>0 && !feed()) for (int i=0;i<live;i++)"),
        ("for (int i=0;i<N;i++) {\n            BlockPos p=pos[i];",
         "for (int i=0;i<live;i++) {\n            BlockPos p=pos[i];"),
        ("last=done;","""last=done;
        if (step==63 || step>=64 && (step-63)%40==0) Pressure59.finish(age,live,step);"""),
        ('Files.writeString(Path.of("ticks.csv"),log);','Pressure59.save();\n                Files.writeString(Path.of("ticks.csv"),log);')
    ])


def hashes():
    return {"bench":hashlib.sha256(generate().encode()).hexdigest()}


@lru_cache(None)
def order(n):
    result=1
    for i in range(n):
        pos=(2*(i%32)<<38)|(2*(i//32%32)<<12)|(5+5*(i//1024))
        result=(31*(31*result+pos)+pos)%(1<<64)
    return result if result<1<<63 else result-(1<<64)


def annotated(rows,stages):
    check(len(rows)==sum(phase[-1] for phase in stages),"length")
    i=0
    for phase,n,warm,length in stages:
        pending=n*(length//8)
        for step in range(length):
            r=rows[i]
            age=60+i
            check((r["tick"],r["phase"],r["t"])==(age,phase,step-warm),"timeline")
            check(r["levels"]==(3 if age<301 else 1),"levels")
            made=n if step%8==7 else 0
            check(r["made"]==r["attempts"]==made and r["order"]==order(made) and
                  r["added"]==r["signals"]==r["calls"]==0,"production or event sequence")
            check(r["wall_ns"]>=r["blocks_ns"]>0 and r["cpu1"]>=r["cpu0"]>=0 and
                  min(r[k] for k in ("begin_ns","alloc_B","heap_B","qin","qout","done","saves"))>=0,"timing")
            if i:
                check(r["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"overlap")
            pending-=made
            check(pending>=0 and (step+1!=length or pending==0),"work left")
            yield dict(r,step=step,pending=pending,size=n)
            i+=1


def validate(rows,job):
    list(annotated(rows,plan(job)))


def build(tmp,reference,code,arms):
    main=tmp/"Bench49.java"
    main.write_text(code,encoding="utf8",newline="\n")
    direct=tmp/"Guard55.java"
    direct.write_text(d.scan(),encoding="utf8",newline="\n")
    java=[main,h.host.JAVA[1],PRESSURE,direct,*d.m.CORE,d.b.GUARD]
    probes={}
    for arm in arms:
        folder=tmp/("scale"+arm)
        folder.mkdir()
        probes[arm]=ref.jar(folder,reference,java,["Tick49","Level49",*d.HOOKS[arm]])
    return probes


def execute(tmp,source,jars,job,out,stages,verify):
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        work=Path(folder)
        with patch.object(h.host,"plan",stages),patch.object(h.host,"validate",verify):
            h.host.execute(work,source,{"A":jars["A"],"time":jars[job[-1]]},job,out)
        shutil.copyfile(work/"pressure.csv",out/(job+"-pressure.csv"))
    log=(lab.WORK/f"guard49-{job}.log").read_text(encoding="utf8",errors="replace")
    return [(int(ms),int(ticks)) for ms,ticks in re.findall(r"Running (\d+)ms or (\d+) ticks behind",log)]


def run(out):
    meta=base.config(JOBS)
    meta.update(sources=sources(),generated=hashes(),plans={j:plan(j) for j in JOBS},warnings={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        jars={"A":old["A"],**build(tmp,old["A"],generate(),"P")}
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        for job in JOBS:
            meta["warnings"][job]=execute(tmp,source,jars,job,out,plan,validate)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
