"""Same inventory payload in a byte array and a SWAR word with explicit synchronous reads."""
import argparse
import gzip
import json
import platform
import subprocess
import tempfile
from pathlib import Path

from planes129_runs import lab,check,FLAGS

EXP=lab.ROOT/"experiments/134"
EARLY=EXP.parent/"131"
JOBS=range(4)
JAVA=[EXP/"Columns134.java",EXP/"Counterexample.java",EARLY/"host/Gate.java",EARLY/"host/Ports.java",
      EARLY/"mod/Engine.java",EXP.parent/"127/host/TickModule.java"]


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),*JAVA)}


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(sources=sources(),flags=FLAGS,os=platform.platform(),runs=len(JOBS),
              base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        stub=root/"World.java"
        stub.write_text("package chronon.host; public final class World {}",encoding="ascii")
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8","-d",root,stub,*JAVA],
                       check=True)
        cmd=[lab.BIN/"java",*FLAGS,"-cp",root]
        (out/"counter.txt").write_bytes(subprocess.check_output([*cmd,"research.Counterexample"],
                                                                cwd=root).replace(b"\r\n",b"\n"))
        for i in JOBS:
            work=root/str(i)
            work.mkdir()
            subprocess.run([*cmd,"research.Columns134",str(i)],cwd=work,check=True,timeout=180)
            (out/f"{i}.csv.gz").write_bytes(gzip.compress((work/"series.csv").read_bytes(),mtime=0))
            (out/f"{i}.txt").write_bytes((work/"trace.txt").read_bytes().replace(b"\r\n",b"\n"))
    check(sources()==meta["sources"],"sources")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
