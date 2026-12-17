"""Cross processor placement and notification specialization at the calibrated capacity point."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import cores53_runs as cpu
import cross61_runs as x
import scan55_runs as compiler
from cross61_runs import h,s,c,base,check,ref,lab,ROWS,labels,plan,SIZE

EXP=lab.ROOT/"experiments/62"
JOBS=[f"{i}A62X" for i in range(4)]
WITNESS=x.EXP/"runs/manifest.json"


def modes(j):
    return "".join(("H" if k in "QC" else "U")*16 for k in labels(j))


def sources():
    return x.sources() | cpu.sources() | compiler.sources() | {
        f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in (Path(__file__),WITNESS)}


def generated():
    bridge=ref.replace(cpu.JAVA.read_text(encoding="utf8"),[("script.length()==544","script.length()==384")])
    main=ref.replace(x.bench(),[
        ("Gate61.select(phase.name.charAt(step/16));","""char selected=phase.name.charAt(step/16);
        Gate61.select(selected=='B'?'C':selected);"""),
        ("if (age==60) install(server.overworld());","if (age==60) { install(server.overworld()); Cpu53.start(); }"),
        ("queue=server.getPendingTasksCount();","Cpu53.before(age);\n        queue=server.getPendingTasksCount();"),
        ("long stop=bean.getCurrentThreadCpuTime();","long stop=bean.getCurrentThreadCpuTime();\n        Cpu53.after(age);"),
        ("Pressure59.save();","Pressure59.save();\n                Cpu53.finish();")])
    return {"Bench49.java":main,"Cpu53.java":bridge}


def hashes():
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in generated().items()}


def build(tmp,a):
    folder=tmp/"clock"
    folder.mkdir()
    java=[h.host.JAVA[1],s.PRESSURE,c.CLOSED,*x.JAVA]
    for name,code in generated().items():
        src=folder/name
        src.write_text(code,encoding="utf8",newline="\n")
        java.append(src)
    return ref.jar(folder,a,java,["Tick49","Level49","Progress61"])


def annotated(raw,job):
    for t in s.annotated(raw,plan(job)):
        label=labels(job)[t["step"]//16]
        enabled=label in "BC"
        check((t["label"],t["mode"],t["hits"],t["skipped"])==
              (ord(label),2*enabled,SIZE*enabled,SIZE*enabled),"timing witness")
        yield dict(t,arm=label)


def validate(rows,job):
    list(annotated(rows,job))


def run(out):
    x.verify_spy(x.EXP/"runs/observer61.csv")
    meta=compiler.prepare(JOBS,plan,sources(),hashes())
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        jars={"A":old["A"],"X":build(tmp,old["A"])}
        native=compiler.compile_bridge(tmp)
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["dll"]=lab.digest(native)
        for j in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                shutil.copyfile(native,work/"cpu.dll")
                m=meta["masks"]
                (work/"cpu.txt").write_text(f"{m['H']}\n{m['L']}\n{modes(j)}\n",encoding="ascii")
                with patch.object(h.host,"plan",plan),patch.object(h.host,"validate",validate):
                    h.host.execute(work,source,{"A":jars["A"],"time":jars["X"]},j,out)
                meta["original"][j]=int((work/"original.txt").read_text())
                (out/(j+"-cpu.csv.gz")).write_bytes(gzip.compress((work/"cpu.csv").read_bytes(),mtime=0))
                shutil.copyfile(work/"pressure.csv",out/(j+"-pressure.csv"))
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
