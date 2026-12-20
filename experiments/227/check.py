"""Compile the real instrumented source tree and test the hot path. Never launch Minecraft."""
from pathlib import Path
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"tools"))
import hot227_runs as hot
from hot227_runs import lab,check

base=hot.base.q.build.base


def run(root):
    ref=json.loads((HERE.parent/"162/runs/manifest.json").read_text(encoding="utf8"))
    check(lab.digest(base.BUNDLE)==ref["bundle"] and lab.digest(base.MAPPINGS)==ref["mappings"],"game inputs")
    jars=base.unpack(root)
    check([lab.digest(jar) for jar in jars]==ref["libraries"],"runtime")
    cp=os.pathsep.join(map(str,jars))
    src=root/"src"
    src.mkdir()
    paths=hot.instrument(hot.base.q.build.compile_sources(src),src)
    agent=root/"check227.jar"
    subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--add-exports",base.EXPORT,
                    "-d",root/"classes","-cp",cp,*paths,HERE/"Check227.java"],check=True)
    base.jar(agent,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Check227\r\n\r\n"})
    shutil.copyfile(hot.base.prev.SITES,root/"sites214.txt")
    subprocess.run([lab.BIN/"java","--add-exports",base.EXPORT,"-Dhot227=true","-Dtrace214=true",
                    "-Ddual227=true","-Dunload227=true","-Dscan220=trace","-Dcover219=true",
                    "-javaagent:"+str(agent),"-cp",str(agent)+os.pathsep+cp,
                    "chronon.live.Check227"],cwd=root,check=True)
    with (root/"flight227.csv").open(encoding="utf8") as f:
        events=list(csv.DictReader(f))
    check(sum(e["kind"]=="Pulse227" for e in events)==3,"JFR clock")
    check(any(e["kind"]=="Region227" and e["value"]=="1024" for e in events),"JFR writes")
    check(any(e["kind"]=="ThreadPark" and e["main"]=="1" for e in events),"wait")
    check(any(e["kind"]=="Compilation" for e in events),"JIT")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
