"""Factor empty-source lookup and progress notifications on identical live objects."""
import gzip
import hashlib
from pathlib import Path
import re
import shutil
import tempfile
import argparse
from unittest.mock import patch

import link65_runs as link
import clock62_runs as clock
from clock62_runs import x,cpu,compiler,h,s,c,base,check,ref,lab,labels,plan,SIZE,WITNESS

EXP=lab.ROOT/"experiments/66"
JOBS=[f"{i}A66X" for i in range(4)]


def modes(j):
    return "H"*x.LENGTH


def sources():
    return clock.sources() | link.sources() | {f.relative_to(lab.ROOT).as_posix():lab.digest(f)
                                  for f in (Path(__file__),link.EXP/"runs/fast65.csv")}


def generated():
    code=clock.generated()
    code["Fast65.java"]=ref.replace(link.CORE[0].read_text(encoding="utf8"),[
        ("if (!(hopper instanceof Link65 link))","if (!enabled || !(hopper instanceof Link65 link))"),
        ("link.chronon$record();","skips++;"),
        ("private Fast65()","public static boolean enabled;\n    public static int skips;\n    private Fast65()")])
    code["Bench49.java"]=ref.replace(code["Bench49.java"],[
        ('hits,skipped\\n','hits,skipped,empty\\n'),
        ("Gate61.hits,Gate61.skipped}","Gate61.hits,Gate61.skipped,Fast65.skips}"),
        ("char selected=phase.name.charAt(step/16);","""char selected=phase.name.charAt(step/16);
        Fast65.enabled=selected=='Q' || selected=='C';
        Fast65.skips=0;"""),
        ('System.out.println("CERT60 "+live+" "+approval);','''System.out.println("CERT60 "+live+" "+approval);
        long b=System.nanoTime();
        for (int i=0;i<live;i++) Fast65.bind(level,pos[i].above(),hoppers[i]);
        System.out.println("BIND66 "+live+" "+(System.nanoTime()-b));''')])
    return code


def hashes():
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in generated().items()}


def build(tmp,a):
    folder=tmp/"clock"
    folder.mkdir()
    java=[h.host.JAVA[1],s.PRESSURE,c.CLOSED,*x.JAVA,*link.m.CORE,*link.CORE[1:]]
    for name,code in generated().items():
        src=folder/name
        src.write_text(code,encoding="utf8",newline="\n")
        java.append(src)
    return ref.jar(folder,a,java,["Tick49","Level49","Progress61","Store65","Pull65","Barrel56"])


def annotated(raw,job):
    for t in s.annotated(raw,plan(job)):
        label=labels(job)[t["step"]//16]
        enabled=label in "BC"
        check((t["label"],t["mode"],t["hits"],t["skipped"])==
              (ord(label),2*enabled,SIZE*enabled,SIZE*enabled),"timing witness")
        check(t["empty"]==SIZE*(label in "QC"),"empty pulls")
        yield dict(t,arm=label)


def validate(rows,job):
    list(annotated(rows,job))


def run(out):
    import link65_report
    link65_report.verify(x.r.pressure(link.EXP/"runs/fast65.csv"),True)
    meta=compiler.prepare(JOBS,plan,sources(),hashes())
    meta["costs"]={}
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
                log=(lab.WORK/f"guard49-{j}.log").read_text(encoding="utf8",errors="replace")
                hits=re.findall(r"^(CERT60|RELEASE60|BIND66) (\d+) (\d+)\s*$",log,re.M)
                check([(k,int(v)) for k,v,t in hits]==[(k,SIZE) for k in ("CERT60","BIND66","RELEASE60")],"setup")
                meta["costs"][j]={k:int(t) for k,v,t in hits}
                meta["original"][j]=int((work/"original.txt").read_text())
                (out/(j+"-cpu.csv.gz")).write_bytes(gzip.compress((work/"cpu.csv").read_bytes(),mtime=0))
                shutil.copyfile(work/"pressure.csv",out/(j+"-pressure.csv"))
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
