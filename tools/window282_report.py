"""Check full read order, stale snapshots and one failed reply with the actual storage worker."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import blank262_runs as original
from blank262_runs import lab,base,check
from order274_report import jars,write
from contact280_report import rows

EXP=lab.ROOT/"experiments/282"
JAVA=EXP/"Window.java"
PROBE=EXP/"ReadAhead.java"


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (Path(__file__),JAVA,PROBE,original.CASES,original.JAVA,EXP/"Plan.md")}


def run(root,lib):
    check(not root.exists() and root.is_relative_to((lab.ROOT/".local").resolve()),"fresh isolated path")
    libs={p.name:lab.digest(p) for p in lib.glob("*.jar")}
    check(libs==jars(),"version")
    with tempfile.TemporaryDirectory(dir=lab.ROOT/".local",ignore_cleanup_errors=True) as tmp:
        work=Path(tmp)
        jar=work/"window.jar"
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
            "-d",work,JAVA,PROBE,original.CASES,original.JAVA],check=True,cwd=tmp)
        base.jar(jar,work,{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\nPremain-Class: chronon.live.Window\n\n"})
        store={}
        for n in (1,32):
            here=work/str(n)
            here.mkdir()
            r=subprocess.run([lab.BIN/"java","-Xms512m","-Xmx1G","--add-exports",base.EXPORT,
                f"-javaagent:{jar}={n}","-cp",f"{jar};{lib}/*","chronon.live.ReadAhead"],
                cwd=here,timeout=120,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if r.returncode or b"isolated slot failure" not in r.stdout:
                print(r.stdout.decode("utf8","replace")[-1600:])
                raise RuntimeError("fixture")
            for name in ("cases","window"):
                store[f"{n}-{name}.csv"]=(here/(name+".csv")).read_bytes().replace(b"\r\n",b"\n")
        path=root/"runs"
        path.mkdir(parents=True)
        for name,data in store.items():(path/name).write_bytes(data)
        state=dict(sources=sources(),files=lab.manifest(path),libs=libs,
            java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT))
        (path/"manifest.json").write_text(json.dumps(state,indent=2)+"\n",encoding="ascii",newline="\n")


def report(root,out):
    path=root/"runs"
    state=json.loads((path/"manifest.json").read_bytes())
    check(state["sources"]==sources() and state["libs"]==jars() and 'version "21.' in state["java"]
          and state["files"]=={p.name:lab.digest(p) for p in path.glob("*.csv")},"inputs")
    summary=[]
    for n in (1,32):
        records=rows(path,f"{n}-cases")
        checks=rows(path,f"{n}-window")
        check(checks and all(r["width"]==r["peak"]==str(n) and r["issued"]==r["done"]=="1024"
              for r in checks) and sum(int(r["failed"]) for r in checks)==1,"scan receipts")
        if n==1:ref=records
        check(len(ref)==len(records)==44 and records[:35]==rows(original.EXP/"runs","B-cases")[:35],"original controls")
        for a,b in zip(ref,records):
            check(a.keys()==b.keys() and all(a[k]==b[k] for k in a if k!="result"),"coordinate")
            if b["case"]=="late" and b["site"]!="cold":
                check(a["result"]=="1" and int(b["result"])==int(n==1),"missing race")
            else:check(a==b,"unexpected change")
        def mask(name):return "".join(r["result"] for r in records if r["case"]==name)
        check(mask("mixed")=="0110" and mask("fault")=="01" and mask("late")[-1]=="1","contents")
        summary.append(dict(width=n,regions=len(checks),slots=len(checks)*1024,failures=1,
            observations=len(records),different=sum(a!=b for a,b in zip(ref,records)),
            late=mask("late"),mixed=mask("mixed"),fault=mask("fault")))
    write({"summary":summary},out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--capture",type=Path)
    args=p.parse_args()
    if args.capture:run(args.root.resolve(),args.capture.resolve())
    report(args.root,args.output)
