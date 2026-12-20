"""Real Shapes.collide and the experimental getter on identical pre-publication prefixes."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile
import order274_report as ref
import ground277_runs as live
from order274_report import ROOT,lab,check,write
from contact275_report import GRAVITY

EXP=ROOT/"experiments/279"
CELLS=ROOT/"experiments/276/cells.csv"
PROBE=EXP/"Contact.java.in"


def sources():
    return {p.relative_to(ROOT).as_posix():lab.digest(p) for p in
            (PROBE,EXP/"Plan.md",live.WATCH,live.prev.CELLS,CELLS,Path(__file__))}


def actual_id():
    with CELLS.open(encoding="ascii") as f:
        material,={row["actual"] for row in csv.DictReader(f)}
    return material


def capture(root,lib):
    cp=sorted(lib.resolve().glob("*.jar"),key=lambda p:int(p.stem))
    check({p.name:lab.digest(p) for p in cp}==ref.jars(),"1.21.1 server libraries")
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as folder:
        tmp=Path(folder)
        layer=live.prev.CELLS.read_text(encoding="utf8").replace("__ENABLED__","true").replace("__FLOOR__","-61")
        text=PROBE.read_text(encoding="utf8").replace("__LAYER__",layer)
        text=text.replace("__WATCH__",live.WATCH.read_text(encoding="utf8"))
        (tmp/"Contact.java").write_text(text,encoding="utf8")
        args=["--add-exports",ref.EXPORT,"-cp",os.pathsep.join(map(str,[tmp,*cp]))]
        subprocess.run([lab.BIN/"javac","-proc:none",*args,"-d",tmp,"Contact.java"],check=True,cwd=tmp)
        subprocess.run([lab.BIN/"java",*args,"chronon.probe.Contact",actual_id()],check=True,cwd=tmp,timeout=90)
        jdk=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
        (root/"runs").mkdir(parents=True)
        path=root/"runs/contact.csv"
        path.write_bytes((tmp/"contact.csv").read_bytes())
        state=dict(sources=sources(),libs=ref.jars(),order=lab.digest(path),java=jdk)
        (root/"runs/manifest.json").write_text(json.dumps(state,indent=2)+"\n",encoding="ascii",newline="\n")


def report(root,out):
    path=root/"runs/contact.csv"
    m=json.loads((root/"runs/manifest.json").read_text())
    check(m["sources"]==sources() and m["libs"]==ref.jars() and 'version "21.' in m["java"] and
          m["order"]==lab.digest(path),"runtime or source")
    with path.open(encoding="ascii") as f:cases=list(csv.DictReader(f))
    check([r["input"] for r in cases]==["grass","removed"],"order")
    rows=[]
    for i,r in enumerate(cases):
        check(float(r["dy"])==GRAVITY and float(r["early"])==0 and float(r["actual"])==i*GRAVITY and
              r["retired"]=="1" and int(r["detected"])==i,"expected late detection")
        rows.append(dict(world=r["input"],support=actual_id(),template_y=-60+float(r["early"]),
                         actual_y=-60+float(r["actual"]),different=i,retired=int(r["retired"])))
    write({"choice":rows},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--capture",type=Path)
    args=p.parse_args()
    if args.capture:capture(args.root,args.capture)
    report(args.root,args.output)
