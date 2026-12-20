"""Exercise real IOWorker instances against fixed records and ordered edits, no launcher."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import tempfile
from loader_remote import lab,base,check

EXP=lab.ROOT/"experiments/262"
JAVA=EXP/"Blank.java"
CASES=EXP/"Cases.java"
MODES="BSE"


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (JAVA,CASES,EXP/"Plan.md",Path(__file__),Path(base.__file__),Path(lab.__file__))}


def agent(work,cases=False):
    jar=work/"blank.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
                         "-d",tmp,JAVA,*([CASES] if cases else [])],check=True)
        base.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Blank\r\n\r\n"})
    return jar


def run(out,work,home):
    for p in (work,out):
        check(p.is_relative_to(lab.WORK.resolve()) and not p.exists(),"new paths under .local")
        p.mkdir(parents=True)
    runtime=lab.manifest(home/"lib")
    jar=agent(work,True)
    for mode in MODES:
        here=work/mode
        here.mkdir()
        command=[lab.BIN/"java","-Xms512m","-Xmx1G","-Dfile.encoding=UTF-8","--add-exports",base.EXPORT,
            f"-javaagent:{jar}={mode},proof.csv","-cp",f"{jar};{home}/lib/*","chronon.live.Cases"]
        with (here/"job.log").open("wb") as f:
            subprocess.run(command,cwd=here,check=True,timeout=100,stdout=f,stderr=subprocess.STDOUT)
        text=(here/"job.log").read_text(encoding="utf8",errors="replace")
        check("CASES "+mode in text and ("injected first scan" in text)==(mode!="B"),"fixture")
        for name in ("cases","proof"):
            (out/f"{mode}-{name}.csv").write_bytes((here/f"{name}.csv").read_bytes())
        (out/f"{mode}-errors.txt").write_text("".join(s.strip()+"\n" for s in text.splitlines()
            if s.strip().startswith(("java.io.IOException: injected first scan","Caused by: java.io.IOException: injected first scan"))),
            encoding="ascii",newline="\n")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),runtime=runtime,
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        agent=lab.digest(jar),sources=sources(),files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","seed"):parser.add_argument(name,type=Path)
    a=parser.parse_args()
    run(a.output.resolve(),a.work.resolve(),a.seed.resolve())
