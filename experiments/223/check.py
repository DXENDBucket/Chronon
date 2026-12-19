"""Verify the 1.21.1 class hooks and ordered future selector without starting the server."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"tools"))
import vanilla127_build as base
from vanilla127_build import lab,check


def run(root):
    ref=json.loads((HERE.parent/"162/runs/manifest.json").read_text(encoding="utf8"))
    check(lab.digest(base.BUNDLE)==ref["bundle"] and lab.digest(base.MAPPINGS)==ref["mappings"],"game inputs")
    jars=base.unpack(root)
    check([lab.digest(jar) for jar in jars]==ref["libraries"],"runtime")
    cp=os.pathsep.join(map(str,jars))
    agent=root/"check223.jar"
    subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--add-exports",base.EXPORT,
                    "-d",root/"classes","-cp",cp,HERE/"Subset223.java",HERE/"Check223.java"],check=True)
    base.jar(agent,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Check223\r\n\r\n"})
    for mode in ("verify","array","trace","off"):
        work=root/mode
        work.mkdir()
        subprocess.run([lab.BIN/"java","--add-exports",base.EXPORT,"-Dsubset223="+mode,
                        "-javaagent:"+str(agent),"-cp",str(agent)+os.pathsep+cp,
                        "chronon.live.Check223"],cwd=work,check=True)
        if mode=="verify":
            with (work/"subset223.csv").open(encoding="utf8") as stream:
                row,=csv.DictReader(stream)
            r={k:int(v) for k,v in row.items()}
            check(r["visible"]==r["verified"]==r["skipped"]+r["queries"],"identities")
            check(0<r["ticking"]<r["queries"] and r["skipped"]>0,"future paths")
            check(r["resumed"]==4 and r["builds"]>0 and r["reused"]>0,"revisions")
            print(json.dumps(r,sort_keys=True),flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        run(Path(tmp))
