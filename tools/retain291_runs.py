"""Run the bounded retention counterexamples on real vanilla storage."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import tempfile
import blank262_runs as baseline
from blank262_runs import lab,base,check

EXP=lab.ROOT/"experiments/291"
JAVA=EXP/"Retain.java"
MODES=("off","shadow","live")


def sources():
    return baseline.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (JAVA,EXP/"Trace.java",EXP/"Plan.md",Path(__file__))}


def run(out,work,home):
    for p in (work,out):
        check(p.is_relative_to(lab.WORK.resolve()) and not p.exists(),"new paths under .local")
        p.mkdir(parents=True)
    runtime=lab.manifest(home/"lib")
    jar=work/"retain.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
             "-d",tmp,JAVA,EXP/"Trace.java",baseline.JAVA,baseline.CASES],check=True)
        base.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Retain\r\n\r\n"})
    for mode in MODES:
        here=work/mode
        here.mkdir()
        cmd=[lab.BIN/"java","-Xms512m","-Xmx1G","-Dfile.encoding=UTF-8","--add-exports",base.EXPORT,
             "-Dretain291="+mode,"-DretainLimit=4096",f"-javaagent:{jar}","-cp",f"{jar};{home}/lib/*","chronon.live.Trace"]
        with (here/"job.log").open("wb") as f:
            subprocess.run(cmd,cwd=here,check=True,timeout=90,stdout=f,stderr=subprocess.STDOUT)
        text=(here/"job.log").read_text(encoding="utf8",errors="replace")
        check("RETAIN "+mode in text and "injected write" in text,"fixture")
        for name in ("result","retain"):
            (out/f"{mode}-{name}.csv").write_bytes((here/f"{name}.csv").read_bytes())
    info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),runtime=runtime,
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        agent=lab.digest(jar),sources=sources(),files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("output","work","seed"):p.add_argument(k,type=Path)
    a=p.parse_args()
    run(a.output.resolve(),a.work.resolve(),a.seed.resolve())
