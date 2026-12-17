"""Balanced prefix-history experiment with unchanged experiment 49 content and timing jars."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import guard49_runs as host
from guard49_contract import check, lab, h, environment, build
from guard49_report import event_order

EXP=lab.ROOT/"experiments/50"
OLD=host.EXP/"runs/manifest.json"
# Four treatments. Every position and every directed adjacent pair occurs once.
ORDERS=(("AI","BI","BF","AF"),("BI","AF","AI","BF"),
        ("AF","BF","BI","AI"),("BF","AI","AF","BI"))
JOBS=[str(i)+k for i,order in enumerate(ORDERS) for k in order]
SUFFIX=[("sparse",64,64,160),("repeat",64,64,160)]


def plan(job):
    check(job[-2:] in ORDERS[0],"condition")
    prior=("idle",0,128,224) if job[-1]=="I" else ("busy",4096,128,224)
    return [prior,*SUFFIX]


def sources():
    return host.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),Path(host.__file__),lab.ROOT/"tools/guard49_report.py",OLD)}


def config(jobs):
    environment()
    java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT)
    ref=json.loads(OLD.read_text())
    check(java.split()==ref["java"].split(),"java")
    data=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=java,logical=os.cpu_count(),sources=sources(),jobs=jobs,
              plans={k:plan(k) for k in ORDERS[0]},flags=lab.FLAGS,properties=lab.PROPS)
    if os.name=="nt":
        data["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
           "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
           "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
    return data


def setup(tmp):
    source=tmp/"snapshot"
    with zipfile.ZipFile(h.SNAP) as z:
        z.extractall(source)
    ref=json.loads((h.REF/"capacity/environment.json").read_text())
    check(lab.manifest(source)==ref["snapshot"],"world")
    jars={k:build(tmp,k) for k in "AB"}
    jars["time"]=host.probes(tmp,jars["A"])["time"]
    old=json.loads(OLD.read_text())["jars"]
    check(all(lab.digest(p)==old[k] for k,p in jars.items()),"expected original content and probe")
    return source,jars


def validate(rows,job):
    i=0
    for name,n,warm,length in plan(job):
        for step in range(length):
            row=rows[i]
            age=60+i
            made=n if step%8==7 else 0
            check((row["tick"],row["phase"],row["t"])==(age,name,step-warm),"input")
            check(row["levels"]==(3 if age<301 else 1),"dimension coverage")
            check(row["made"]==row["attempts"]==made and row["order"]==event_order(made)
                  and row["added"]==row["calls"]==row["signals"]==0,"ordered production")
            check(row["begin_ns"]>=0 and row["wall_ns"]>=row["blocks_ns"]>0 and
                  row["cpu1"]>=row["cpu0"]>=0 and row["alloc_B"]>=0 and row["heap_B"]>0 and
                  min(row[k] for k in ("qin","qout","done","saves"))>=0,"timing")
            if i:
                check(row["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"overlap")
            i+=1
    check(i==len(rows),"tick coverage")


def execute(work,source,jars,job,out,flags=()):
    print("Starting",job,flush=True)
    shutil.copytree(lab.LIB,work/"libraries")
    shutil.copytree(source,work/"world")
    (work/"mods").mkdir()
    for jar in (jars[job[-2]],jars["time"]):
        shutil.copyfile(jar,work/"mods"/jar.name)
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(lab.PROPS,encoding="ascii")
    (work/"plan.csv").write_text("".join(",".join(map(str,p))+"\n" for p in plan(job)),encoding="ascii")
    log=lab.WORK/f"history50-{job}.log"
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,*flags,"@"+lab.ARGS.as_posix(),"nogui"],
                  cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=240)
    text=log.read_text(encoding="utf8",errors="replace")
    check(not rc.returncode and text.count("AUDIT49 ")==3 and text.count("DONE49 544")==1 and
          "All dimensions are saved" in text and "/ERROR]" not in text and "Failed to save" not in text
          and "Failed to store chunk" not in text,str(log))
    rows=work/"ticks.csv"
    path=out/(job+".csv.gz")
    path.write_bytes(gzip.compress(rows.read_bytes(),mtime=0))
    validate(host.records(path),job)
    return text.count("Can't keep up")


def finish(meta,out):
    check(all(lab.digest(lab.ROOT/k)==v for k,v in meta["sources"].items()),"driver drift")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


def run(out):
    meta=config(JOBS)
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        source,jars=setup(Path(temp))
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["warnings"]={}
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=temp) as work:
                meta["warnings"][job]=execute(Path(work),source,jars,job,out)
    finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
