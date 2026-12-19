"""Run the isolated 1.21.1 method-body differential. No server is launched."""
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
    agent=root/"check220.jar"
    subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--add-exports",base.EXPORT,
                    "-d",root/"classes","-cp",cp,HERE/"Scan220.java",HERE/"Check220.java"],check=True)
    base.jar(agent,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Check220\r\n\r\n"})
    totals={}
    for mode in ("verify","trace","array","both"):
        work=root/mode
        work.mkdir()
        subprocess.run([lab.BIN/"java","--add-exports",base.EXPORT,"-Dscan220="+mode,
                        "-javaagent:"+str(agent),"-cp",str(agent)+os.pathsep+cp,
                        "chronon.live.Check220"],cwd=work,check=True)
        data=work/"scan220.csv"
        if mode=="array":
            check(not data.exists(),"unexpected trace")
            continue
        with data.open(encoding="utf8") as stream:
            row,=csv.DictReader(stream)
        r=totals[mode]={k:int(v) for k,v in row.items()}
        check(r["budget"]>=r["checks"]>r["accessible"]>r["ready"]>r["timed"]>
              r["attempted"]>r["saved"]>0,"gate counts")
        check(r["drop_seen"]>=r["scheduled"]>200 and r["drained"]>2000 and r["denied"]>0,"unload paths")
        if mode=="verify":
            check(r["verified_tick"]==r["tick_visible"]>r["copied"]>0,"tick order")
            check(r["checks"]>r["verified_scan"]>0 and 0<r["reused"]<r["unloads"],"fallback")
        else:
            check(r["verified_tick"]==r["verified_scan"]==0,"unexpected verification")
    for field in totals["trace"]:
        if field not in ("tick_visible","builds","copied","reused","verified_tick","verified_scan"):
            check(len({r[field] for r in totals.values()})==1,"inconsistent trace "+field)
    print(json.dumps(totals["verify"],sort_keys=True))


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        run(Path(tmp))
