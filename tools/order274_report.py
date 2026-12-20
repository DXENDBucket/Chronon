"""Run the 1.21.1 sorter with a controlled worker, or recheck its recorded choices without Java."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import tempfile
from visit255_report import check,write
from repeat270_runs import lab

ROOT=lab.ROOT
EXP=ROOT/"experiments/274"
JAVA=(EXP/"Order.java",ROOT/"experiments/271/Inline.java")
EXPORT="java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"


def sources():
    return {f.relative_to(ROOT).as_posix():lab.digest(f) for f in (*JAVA,EXP/"Plan.md")}


def jars():
    ref=json.loads((ROOT/"experiments/272/runs/manifest.json").read_text(encoding="utf8"))
    return {Path(k).name:v for k,v in ref["server"].items() if k.startswith("lib/")}


def capture(path,folder):
    lib=folder.resolve()
    cp=sorted(lib.glob("*.jar"),key=lambda p:int(p.stem))
    check(cp and {p.name:lab.digest(p) for p in cp}==jars(),"requires the same runtime as 272")
    path=path.resolve()
    check(not path.exists(),"new runs directory required")
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as temp:
        tmp=Path(temp)
        def run(tool,*args):
            return subprocess.run([lab.BIN/tool,*args],cwd=tmp,timeout=90,check=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        opts=["--add-exports",EXPORT,"-cp",os.pathsep.join(map(str,[tmp,*cp]))]
        try:
            run("javac","-proc:none",*opts,"-d",tmp,*JAVA)
            run("java",*opts,"-Dinline271=true","chronon.probe.Order","order.csv")
        except subprocess.CalledProcessError as exc:
            print(exc.stdout.decode("utf8",errors="replace")[-3000:])
            raise
        data=tmp/"order.csv"
        m=dict(java=run("java","-version").stdout.decode("ascii").replace("\r",""),
               libs=jars(),sources=sources(),orders=lab.digest(data))
        path.mkdir(parents=True)
        (path/"order.csv").write_bytes(data.read_bytes())
        (path/"manifest.json").write_text(json.dumps(m,indent=2)+"\n",encoding="ascii",newline="\n")


def report(path,out):
    order=path/"order.csv"
    m=json.loads((path/"manifest.json").read_text(encoding="ascii"))
    check(m["libs"]==jars() and m["sources"]==sources() and m["orders"]==lab.digest(order)
          and 'version "21.' in m["java"],"probe or runtime changed")
    with order.open(encoding="ascii") as f:rows=list(csv.DictReader(f))
    grid={(int(v["same"]),int(v["rankB"]),int(v["turns_before_B"])):v for v in rows}
    check(len(rows)==len(grid)==24,"missing worker schedules")
    comparisons=[]
    for same in range(2):
        for rank in (10,20,30):
            for gap in (-1,0,1,2):
                v=grid[same,rank,gap]
                direct=gap<0
                check(v["executor"]==("caller" if direct else "worker") and
                      (int(v["pool_turns"])==0)==direct and v["order"] in ("AB","BA") and
                      v["winner"]==v["order"][0],"work lost")
                batch=same and rank==20 and gap in (0,1)
                check(int(v["selected_before_B"])==int(gap in (-1,2)) and
                      int(v["ready_before_run"])==(2 if batch else 1) and
                      int(v["pool_turns"])==(0 if direct else 4 if batch else 5),"selection boundary")
                if not same or rank==20:
                    check(v["order"]==("BA" if rank<20 and gap in (0,1) else "AB"),"wrong winner")
                if not direct:
                    inline=grid[same,rank,-1]["order"]
                    comparisons.append(dict(same=same,rankB=rank,turns_before_B=gap,
                        consistent_rank=int(not same or rank==20),worker=v["order"],caller=inline,
                        changed=int(v["order"]!=inline)))
    write({"compare":comparisons},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--capture",type=Path,metavar="LIB")
    args=p.parse_args()
    raw=args.root/"runs"
    if args.capture:capture(raw,args.capture)
    args.output.mkdir(parents=True,exist_ok=True)
    report(raw,args.output)
