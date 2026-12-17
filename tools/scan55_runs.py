"""Phase-balanced within-JVM empty-barrel switch with a no-mixin placebo and CPU class control."""
import argparse
import gzip
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import cores53_runs as cpu
import hopper52_runs as h
import scan55_contract as contract
from scan55_contract import EXP,base,check,lab,replace

ORDER=("PX","XP","XP","PX")
JOBS=[f"{i}A{mode}" for i,pair in enumerate(ORDER) for mode in pair]
MIXINS=["Tick49","Level49"]
PATTERN="01101001"


def plan(job):
    feeds=[("feed0",4096,32,161),("feed26",4096,32,161)]
    if int(job[0])%2:
        feeds.reverse()
    return [("idle",0,128,256),("sparse",64,64,192),*feeds]


def pattern(job):
    return PATTERN if int(job[0])<2 else PATTERN.translate(str.maketrans("01","10"))


def script(job):
    return "".join(pattern(job)[((step-warm)//16)%8] for _,_,warm,length in plan(job) for step in range(length))


def sources():
    return (cpu.sources() | h.sources() | contract.sources() |
            {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))})


def generation():
    bench=replace(cpu.transform(),[
        ('phase.name.equals("feed")','phase.name.startsWith("feed")'),
        ('in[i].setItem(0,','in[i].setItem(phase.name.equals("feed26")?26:0,')])
    bridge=replace(cpu.JAVA.read_text(encoding="utf8"),[
        ('static String script;','static String script,labels;'),
        ('script=config.get(2);','script=config.get(2);\n        labels=config.get(3);'),
        ('script.length()==544','script.length()==labels.length()'),
        ('char next=script.charAt(tick-60);','Gate55.enabled=labels.charAt(tick-60)==\'1\';\n        char next=script.charAt(tick-60);'),
        ('tick,mode,first,last,cycles','tick,mode,first,last,cycles,gate'),
        ('append(end-base).append','append(end-base).append(\',\').append(Gate55.enabled?1:0).append')])
    return {"Bench49.java":bench,"Cpu53.java":bridge}


def hashes():
    return {name:hashlib.sha256(text.encode()).hexdigest() for name,text in generation().items()}


def compile_bridge(tmp):
    native=tmp/"cpu.dll"
    subprocess.run(["rustc","--edition=2021","--crate-type=cdylib","-O","-C","panic=abort",
                    cpu.BRIDGE,"-o",native],cwd=tmp,check=True)
    return native


def build(tmp,reference):
    java=[h.host.JAVA[1],contract.GATE,contract.GUARD]
    for name,source in generation().items():
        path=tmp/name
        path.write_text(source,encoding="utf8",newline="\n")
        java.append(path)
    probes={}
    for mode,extra in (("P",[]),("X",["Guard55"])):
        folder=tmp/mode
        folder.mkdir()
        probes[mode]=contract.jar(folder,reference,java,MIXINS+extra)
    return probes


def validate(rows,job):
    list(h.annotated(rows,plan(job)))


def prepare(jobs,stages,files,generated):
    meta=base.config(jobs)
    meta.update(sources=files,generated=generated,plans={job:stages(job) for job in jobs})
    meta["cpus"]=cpu.topology()
    meta["masks"]=cpu.masks(meta["cpus"])
    meta["rustc"]=subprocess.check_output(["rustc","-Vv"],text=True).splitlines()
    meta["original"]={}
    return meta


def execute(tmp,source,jars,native,meta,job,out,labels,modes,stages,validate_func):
    with tempfile.TemporaryDirectory(dir=tmp) as folder:
        work=Path(folder)
        shutil.copyfile(native,work/"cpu.dll")
        m=meta["masks"]
        (work/"cpu.txt").write_text(f"{m['H']}\n{m['L']}\n{modes}\n{labels}\n",encoding="ascii")
        with patch.object(h.host,"plan",stages),patch.object(h.host,"validate",validate_func):
            h.host.execute(work,source,{"A":jars["A"],"time":jars[job[-1]]},job,out)
        meta["original"][job]=int((work/"original.txt").read_text())
        raw=(work/"cpu.csv").read_bytes()
        (out/(job+"-cpu.csv.gz")).write_bytes(gzip.compress(raw,mtime=0))


def run(root):
    contract.verify(root/"contract")
    meta=prepare(JOBS,plan,sources(),hashes())
    meta["contract"]=lab.digest(root/"contract/manifest.json")
    meta["labels"]={job:pattern(job) for job in JOBS}
    out=root/"runs"
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,old=base.setup(tmp)
        native=compile_bridge(tmp)
        jars={"A":old["A"],**build(tmp,old["A"])}
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["dll"]=lab.digest(native)
        for job in JOBS:
            labels=script(job)
            execute(tmp,source,jars,native,meta,job,out,labels,"H"*len(labels),plan,validate)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    run(parser.parse_args().root)
