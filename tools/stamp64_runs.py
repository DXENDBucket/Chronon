"""One H mask, one physical layout, four lookup modes including in-object generations."""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile

import clock62_runs as clock
from clock62_runs import x,cpu,compiler,lab,s,base,h,ref,c,check,plan,labels,ROWS,SIZE

EXP=lab.ROOT/"experiments/64"
JAVA=[EXP/n for n in ("Lifetime64.java","Stamp64.java","Member64.java")]
JOBS=[f"{i}A64X" for i in range(4)]


def sources():
    return clock.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*JAVA,Path(__file__))}


def generated():
    code=clock.generated()
    code["Bench49.java"]=ref.replace(code["Bench49.java"],[
        ("Gate61.select(selected=='B'?'C':selected);","Lifetime64.select(selected);"),
        ("Closed60.approve","Lifetime64.approve"),("Closed60.clear","Lifetime64.clear")])
    code["Observer60.java"]=observer()
    return code


def observer():
    text=x.observer().replace("Closed60.clear();","Lifetime64.clear();")
    return ref.replace(text,[("Gate61.select","Lifetime64.select"),
        ("Closed60.approve","Lifetime64.approve"),("Closed60.enabled(m)","Lifetime64.enabled(m)"),
        ("eligible=Lifetime64.approve",'''if (Lifetime64.enabled(m)) throw new AssertionError("stale");
            eligible=Lifetime64.approve''')])


def hashes():
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in generated().items()}


def build(tmp,a,test):
    folder=tmp/("observer" if test else "timing")
    folder.mkdir()
    extra=[c.SPY[0]] if test else [h.host.JAVA[1],s.PRESSURE]
    mixins=["Spy60"] if test else ["Tick49","Level49"]
    java=[*extra,c.CLOSED,*JAVA,x.JAVA[0]]
    for name,src in generated().items():
        if (name=="Observer60.java")==test:
            f=folder/name
            f.write_text(src,encoding="utf8",newline="\n")
            java.append(f)
    return ref.jar(folder,a,java,[*mixins,"Member64"])


def verify_spy(path):
    rows=x.r.pressure(path)
    check(len(rows)==96,"observer")
    for i,row in enumerate(rows):
        sensor=int(8<=i%24<16)
        done=int(i%8==7)
        check(row==dict(t=i,sensor=sensor,eligible=1-sensor,dirty=1+done,
                notify=1+done-int(i>=48 and not sensor),seen=sensor*(1+done),
                input=1-done,progress=(i+1)%8,output=(i+1)//8,
                hits=int(i>=24 and not sensor),skipped=int(i>=48 and not sensor)),"visible callback")


def modes(job):
    return "H"*x.LENGTH


def annotated(raw,job):
    for t in s.annotated(raw,plan(job)):
        label=labels(job)[t["step"]//16]
        check((t["label"],t["mode"],t["hits"],t["skipped"])==
              (ord(label),min(2,"PQBC".index(label)),SIZE*(label!="P"),SIZE*(label in "BC")),"witness")
        yield dict(t,arm=label)


def validate(rows,job):
    list(annotated(rows,job))


def run(out):
    meta=compiler.prepare(JOBS,plan,sources(),hashes())
    meta["costs"]={}
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        a=old["A"]
        jars={"A":a,"X":build(tmp,a,False),"V":build(tmp,a,True)}
        native=compiler.compile_bridge(tmp)
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["dll"]=lab.digest(native)
        with tempfile.TemporaryDirectory(dir=tmp) as work:
            ref.h.execute(Path(work),a,jars["V"],ref.h.SNAP,1,3,"observer64",out)
        verify_spy(out/"observer64.csv")
        for j in JOBS:
            compiler.execute(tmp,source,jars,native,meta,j,out,"0"*x.LENGTH,modes(j),plan,validate)
            log=(lab.WORK/f"guard49-{j}.log").read_text(encoding="utf8",errors="replace")
            entries=re.findall(r"^(CERT60|RELEASE60|TAG64) (\d+) (\d+)\s*$",log,re.M)
            check([(k,int(v)) for k,v,t in entries]==[(k,SIZE) for k in ("TAG64","CERT60","RELEASE60")],"setup")
            meta["costs"][j]={k:int(t) for k,v,t in entries}
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
