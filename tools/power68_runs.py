"""Separate two power reads from three post-commit notifications, with the same idle sources."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import epoch67_runs as e
import pull66_runs as p
from pull66_runs import x,cpu,h,s,c,base,check,ref,lab,labels,plan,SIZE,WITNESS,modes,link

EXP=lab.ROOT/"experiments/68"
JOBS=[f"{i}A68X" for i in range(4)]
TRACE=e.EXP/"runs/epoch67.csv"
CORE=[c.CLOSED,*e.CORE,*link.m.CORE,*link.CORE[1:]]
MIXINS=["Tick49","Level49",*e.MIXINS,"Store65","Pull65","Barrel56"]


def sources():
    return p.clock.sources() | link.sources() | e.sources() | {
        f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in (Path(__file__),Path(p.__file__),TRACE)}


def generated():
    code=generate66()
    code["Bench49.java"]=ref.replace(code["Bench49.java"],[
        ("Closed60.approve","Epoch67.approve"),("Closed60.clear","Epoch67.clear"),
        ("Fast65.enabled=selected=='Q' || selected=='C';","Fast65.enabled=true;"),
        ("Gate61.select(selected=='B'?'C':selected);","Epoch67.select(selected);"),
        ("hits,skipped,empty","hits,skipped,empty,store"),
        ("Gate61.mode,Gate61.hits,Gate61.skipped,Fast65.skips",
         "Epoch67.live()?1:0,Epoch67.power,Epoch67.silent,Fast65.skips,Epoch67.store")])
    return code


generate66=p.generated


def hashes():
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in generated().items()}


def build(tmp,a):
    folder=tmp/"power"
    folder.mkdir()
    java=[h.host.JAVA[1],s.PRESSURE,*CORE]
    for name,code in generated().items():
        src=folder/name
        src.write_text(code,encoding="utf8",newline="\n")
        java.append(src)
    return ref.jar(folder,a,java,MIXINS)


def witness(t,label,n):
    extra=t["made"]
    check(t["empty"]==n and t["mode"]==1 and t["label"]==ord(label),"binding")
    check(t["hits"]==(n+extra)*(label in "QC") and
          t["skipped"]==n+extra*(label in "BC") and t["store"]==2*extra*(label in "BC"),"guard counts")


def annotated(raw,job):
    for t in s.annotated(raw,plan(job)):
        label=labels(job)[t["step"]//16]
        witness(t,label,SIZE)
        yield dict(t,arm=label)


def validate(rows,job):
    list(annotated(rows,job))


def run(out):
    import epoch67_report
    epoch67_report.verify(x.r.pressure(TRACE),"epoch67")
    with patch.multiple(p,JOBS=JOBS,sources=sources,hashes=hashes,build=build,validate=validate):
        p.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
