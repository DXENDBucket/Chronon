"""Read, migrate and spend at an equivalent synthetic cut, with no game or other JVM active."""
import argparse
import csv
import io
import json
from pathlib import Path
import platform
import subprocess
import tempfile

from cohort178_runs import EXP,lab,build,check

FILES=[EXP/"Membership.java",build.SRC/"src/Batch.java",Path(__file__)]
FLAGS=["-Xms1G","-Xmx3G","-XX:+UseG1GC"]


def sources():
    return {p.resolve().relative_to(lab.ROOT).as_posix():lab.digest(p) for p in FILES}


def run(out):
    check(not out.exists(),"new output only")
    with tempfile.TemporaryDirectory() as root:
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-d",root,*FILES[:2]],check=True)
        command=[lab.BIN/"java",*FLAGS,"-cp",root,"chronon.live.Membership"]
        text=subprocess.check_output(command,text=True)
    m=dict(sources=sources(),flags=FLAGS,os=platform.platform(),data=text,
           java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True))
    out.write_text(json.dumps(m,indent=2)+"\n",encoding="utf8",newline="\n")


def audit(file):
    meta=json.loads(file.read_text())
    check(meta["flags"]==FLAGS and meta["sources"]==sources() and 'version "21' in meta["java"],"membership test")
    rows=[{k:v if k in ("shape","arm") else int(v) for k,v in r.items()}
          for r in csv.DictReader(io.StringIO(meta["data"]))]
    check([(r["pair"],r["shape"],r["arm"]) for r in rows]==[(p,s,a) for p in range(3)
          for s in ("XSC" if p==1 else "CSX") for a in ("GT" if p==1 else "TG")],"order")
    for shape in "CSX":
        match=[r for r in rows if r["shape"]==shape]
        check(len({r["hash"] for r in match})==1,"read mismatch")
        for r in match:
            grouped=r["arm"]=="G"
            check(r["changed"]==(32 if grouped else 100000) and r["sent"]==32 and r["made"]==63900000+2000000,
                  "edits")
            check(r["raw"]==(56+(12 if shape=="C" else 125004) if grouped else 1200056)
                  and 0<r["gzip"]<r["raw"]+128 and r["reads"]>0 and r["edits"]>0,"measurement")
            yield r


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
