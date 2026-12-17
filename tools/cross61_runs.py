"""Balanced in-process attribution, with a same-code negative control and synchronized outputs."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import notify60_runs as n
from notify60_runs import lab,base,check,h,c,s,ref
import scale59_report as r

EXP=lab.ROOT/"experiments/61"
JAVA=[EXP/"Gate61.java",EXP/"Progress61.java"]
JOBS=[f"{i}A61X" for i in range(4)]
ROWS=("PQCB","QBPC","BCQP","CPBQ")
WARM=128
LENGTH=384
SIZE=55296
FROZEN=n.EXP/"contract/manifest.json"


def labels(job):
    i=int(job[0])
    return "".join(ROWS[(i+k)%4] for k in range(-2,4))


def plan(job):
    return [(labels(job),SIZE,WARM,LENGTH)]


def sources():
    return n.sources() | {f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in (*JAVA,Path(__file__),FROZEN)}


def bench():
    return ref.replace(n.bench("C"),[
        ('order,added,calls,signals\\n','order,added,calls,signals,label,mode,hits,skipped\\n'),
        ("if (step==0 || step>=64 && (step-64)%40==0) Pressure59.reset();",
         "if (step%16==0) Pressure59.reset();\n        Gate61.select(phase.name.charAt(step/16));"),
        ("order,added,calls,signals})","order,added,calls,signals,phase.name.charAt(step/16),Gate61.mode,Gate61.hits,Gate61.skipped})"),
        ("if (step==63 || step>=64 && (step-63)%40==0)","if (step%16==15)") ])


def observer():
    return ref.replace(c.SPY[-1].read_text(encoding="utf8"),[
        ("if (t==0) {","Gate61.select(\"PQBC\".charAt(t/24));\n        if (t==0) {"),
        ("place(w,P.east(),t==8?SENSOR.get():Blocks.REDSTONE_BLOCK);",
         "if (t==0 || t%24!=0) place(w,P.east(),t%24==8?SENSOR.get():Blocks.REDSTONE_BLOCK);"),
        ("progress,output\\n","progress,output,hits,skipped\\n"),
        ("out.getItem(0).getCount()})","out.getItem(0).getCount(),Gate61.hits,Gate61.skipped})"),
        ("if (t==23)","if (t==95)") ])


def hashes():
    return {k:hashlib.sha256(src.encode()).hexdigest() for k,src in {"bench":bench(),"observer":observer()}.items()}


def build(tmp,a,test):
    folder=tmp/("observer" if test else "time61")
    folder.mkdir()
    path=folder/("Observer60.java" if test else "Bench49.java")
    path.write_text(observer() if test else bench(),encoding="utf8",newline="\n")
    extra=[c.SPY[0]] if test else [h.host.JAVA[1],s.PRESSURE]
    mixins=["Spy60"] if test else ["Tick49","Level49"]
    return ref.jar(folder,a,[path,*extra,c.CLOSED,*JAVA],[*mixins,"Progress61"])


def verify_spy(path):
    rows=r.pressure(path)
    check(len(rows)==96,"observer length")
    for i,t in enumerate(rows):
        sensor=int(8<=i%24<16)
        done=int(i%8==7)
        hit=int(i>=48 and not sensor)
        skip=int(i>=72 and not sensor)
        check(t==dict(t=i,sensor=sensor,eligible=1-sensor,dirty=1+done,notify=1+done-skip,
               seen=sensor*(1+done),input=1-done,progress=(i+1)%8,output=(i+1)//8,hits=hit,skipped=skip),
               f"observer {i} {t}")


def annotated(raw,job):
    for t in s.annotated(raw,plan(job)):
        label=labels(job)[t["step"]//16]
        mode={"P":0,"Q":0,"B":1,"C":2}[label]
        check((t["label"],t["mode"],t["hits"],t["skipped"])==
              (ord(label),mode,int(mode>0)*SIZE,int(mode==2)*SIZE),"witness")
        yield dict(t,arm=label)


def validate(rows,job):
    list(annotated(rows,job))


def run(out):
    c.verify(n.EXP/"contract")
    meta=base.config(JOBS)
    meta.update(sources=sources(),generated=hashes(),plans={j:plan(j) for j in JOBS},warnings={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        a=old["A"]
        jars={"A":a,"V":build(tmp,a,True),"X":build(tmp,a,False)}
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        with tempfile.TemporaryDirectory(dir=tmp) as work:
            ref.h.execute(Path(work),a,jars["V"],ref.h.SNAP,1,3,"observer61",out)
        verify_spy(out/"observer61.csv")
        for job in JOBS:
            meta["warnings"][job]=s.execute(tmp,source,jars,job,out,plan,validate)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
