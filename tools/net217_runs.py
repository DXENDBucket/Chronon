"""Replay 211, then change write multiplicity, distinct addresses and delivered result count."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import subprocess
import tempfile

import range208_runs as old
from range208_runs import lab,base,FLAGS

EXP=lab.ROOT/"experiments/217"
RANGE=EXP/"Replace.java.in"
COMMANDS=EXP/"Commands.java.in"
TEST=EXP/"NetTest.java"
JOBS=[str(i)+m for i,seq in enumerate(("WDLBT","DLBTW","LBTWD","BTWDL","TWDLB")) for m in seq]


def sources():
    return old.inputs()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                         for p in (Path(__file__),RANGE,COMMANDS,TEST)}


def replace(folder,p,changes):
    src=p.read_text(encoding="utf8")
    for before,after in changes:
        if src.count(before)!=1: raise ValueError(f"ambiguous template {p.name}: {before}")
        src=src.replace(before,after)
    target=folder/p.name
    target.write_text(src,encoding="utf8",newline="\n")
    return target


def build(tmp):
    classes,mods,jars=base.build(tmp)
    # Replace only temporary copies. All four arms use the same enlarged result array.
    plan=replace(tmp,base.spi.JAVA[1],[
        ("LIMIT=16, MAX=8192","LIMIT=16, MAX=1048576"),
        ("order.size()<=MAX/LIMIT","order.size()<=8192/LIMIT"),
        ("                int op=v%threshold.length;", """                if (COPY && v==2+threshold.length && mode.equals("D")) {
                    repeatTail(fan);
                    break;
                }
                int op=v%threshold.length;"""),
        ("    private void rebuild(",RANGE.read_text(encoding="utf8")+"\n    private void rebuild(")])
    inv=replace(tmp,old.JAVA[0],[
        ('"FPWD"','"FPWDLB"'),
        ('else if (delta!=0) rebuild=true;',"""else if (delta!=0) {
                    if (mode=='B') plan.replaced(i,next);
                    else if (mode=='L') {
                        int unit=delta>0?1:-1;
                        for (int j=0;j<Math.abs(delta);j++) plan.changed(i,unit);
                    } else rebuild=true;
                }""")])
    src=old.BENCH.read_text(encoding="utf8")
    bench=replace(tmp,old.BENCH,[
        (src[src.index("    static final int[] PAIRS"):src.index("    static final int EXTRA")],
         COMMANDS.read_text(encoding="utf8")),
        (src[src.index("    public void accept("):src.index("    public void relay(")],""),
        ("int pairs,stride;","int pairs;"),
        ("undo?pairs*2:0","undo?pairs*2*(branch<0?1:REPEAT[branch]):0"),
        ("stage<8?Fuse.READERS[stage]:8192","stage<8?Fuse.READERS[stage]:FANS[stage-8]"),
        ("stride=stage<8?1:STRIDE[stage-8];","branch=stage-8;"),
        ("stage==7 || stage==STAGES-1","stage==7"),
        ("String mode=job.substring(1);",'String mode=job.endsWith("T")?"B":job.substring(1);'),
        ("default -> (j*3+5)%EXTRA;",'case \'2\' -> (j*5+5)%EXTRA;\n                    default -> (j*7+6)%EXTRA;')])
    subprocess.run([lab.BIN/"javac","--release","21","-proc:none","-encoding","UTF-8",
                    "-cp",classes,"-d",classes,plan,inv,bench,old.TEST,TEST],check=True)
    tests="".join(subprocess.check_output([lab.BIN/"java",*FLAGS,"-Dcopy217="+flag,
                                           "-cp",classes,"NetTest",mods],text=True)
                  for flag in ("false","true"))
    return classes,mods,jars,tests,{p.name:lab.digest(p) for p in (plan,inv,bench)}


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    java=lab.BIN/"java"
    version=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True)
    if 'version "21.' not in version or "WARMUPS=2;" not in base.FUSE.read_text(encoding="utf8"):
        raise ValueError("requires Java 21 and two warmups")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=version,os=platform.platform(),cpu=platform.processor(),flags=FLAGS,warmups=2,
              jobs=JOBS,sources=sources())
    with tempfile.TemporaryDirectory(dir=lab.WORK) as td:
        tmp=Path(td)
        classes,mods,meta["jars"],test,meta["generated"]=build(tmp)
        print(test,flush=True)
        (out/"contract.txt").write_text(test,encoding="ascii",newline="\n")
        for j in JOBS:
            print("Starting",j,flush=True)
            subprocess.run([java,*FLAGS,"-Dcopy217="+str(j.endswith("T")).lower(),
                            f"-Xlog:gc:file={j}.log:uptimenanos,tags","-cp",classes,"Scope",mods,j],
                           cwd=tmp,check=True,timeout=120)
            for name,ext in (("ticks.csv",".csv.gz"), *((str(t)+".bin",f"-{t}.bin.gz") for t in (512,640,1024))):
                (out/(j+ext)).write_bytes(gzip.compress((tmp/j/name).read_bytes(),mtime=0))
            for key,ext in (("plan",".txt"),("cost",".csv")):
                (out/(j+"-"+key+ext)).write_bytes((tmp/j/(key+ext)).read_bytes())
            (out/(j+"-gc.txt")).write_text((tmp/(j+".log")).read_text(),encoding="ascii",newline="\n")
        if meta["sources"]!=sources() or meta["jars"]!=lab.manifest(mods):
            raise ValueError("inputs changed during collection")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    run(p.parse_args().output)
