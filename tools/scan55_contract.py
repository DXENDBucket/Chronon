"""Install the experimental guard only in a disposable replay of experiment 54."""
import argparse
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import zipfile

import cache54 as ref
from cache54 import base,h,check,lab,build

EXP=lab.ROOT/"experiments/55"
GATE=EXP/"Gate55.java"
GUARD=EXP/"Guard55.java"
FROZEN=ref.EXP/"runs/manifest.json"
JOBS=["scan55","count55"]


def sources():
    return ref.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (FROZEN,GATE,GUARD,Path(__file__))}


def replace(source,pairs):
    for old,new in pairs:
        check(source.count(old)==1,"source changed: "+old)
        source=source.replace(old,new)
    return source


def jar(folder,reference,java,mixins):
    with patch.object(base.host,"JAVA",java):
        probe=base.host.probes(folder,reference)["time"]
    target=folder/"line-probe.jar"
    with zipfile.ZipFile(probe) as src,zipfile.ZipFile(target,"w") as dst:
        for name in src.namelist():
            content=src.read(name)
            if name=="guard49.mixins.json":
                conf=json.loads(content)
                conf["mixins"]=mixins
                content=json.dumps(conf).encode()
            dst.writestr(zipfile.ZipInfo(name),content)
    return target


def generated(folder,path,pairs):
    f=folder/path.name
    f.write_text(replace(path.read_text(encoding="utf8"),pairs),encoding="utf8",newline="\n")
    return f


def check_reference(path):
    original=json.loads(FROZEN.read_text())
    check(lab.digest(path)==original["files"]["cache54-0.csv"],"reference trace")
    ref.verify(ref.read(path))


def counted(folder):
    gate=generated(folder,GATE,[("private Gate55()","public static int checks,skips;\n    private Gate55()")])
    guard=generated(folder,GUARD,[
        ("if (barrel.isEmpty()) {","Gate55.checks++;\n        if (barrel.isEmpty()) {\n            Gate55.skips++;")])
    probe=generated(folder,ref.JAVA,[
        ('Files.writeString(Path.of("line.csv"),log);',
         'Files.writeString(Path.of("counts.txt"),Gate55.checks+","+Gate55.skips);\n                Files.writeString(Path.of("line.csv"),log);')])
    return [probe,guard,gate]


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta["sources"]=sources()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        reference=build(tmp,"A")
        meta["jars"]={"A":lab.digest(reference)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            java=counted(folder) if job=="count55" else [ref.JAVA,GUARD,GATE]
            probe=jar(folder,reference,java,["Guard55"])
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                h.execute(Path(work),reference,probe,h.SNAP,1,3,job,out)
                check_reference(out/(job+".csv"))
                if job=="count55":
                    counts=(Path(work)/"counts.txt").read_text().strip()
                    (out/"counts.txt").write_text(counts+"\n",encoding="ascii",newline="\n")
                    check(counts=="38,24","hook coverage "+counts)
    base.finish(meta,out)


def verify(path):
    meta=ref.old.manifest(path,["counts.txt",*(job+".csv" for job in JOBS)])
    original=json.loads(FROZEN.read_text())
    check(meta["sources"]==sources() and meta["jobs"]==JOBS and meta["flags"]==lab.FLAGS and
          meta["properties"]==lab.PROPS and meta["jars"]["A"]==original["jars"]["A"] and
          meta["java"].split()==original["java"].split() and len(set(meta["jars"].values()))==3,"contract")
    for job in JOBS:
        check_reference(path/(job+".csv"))
    check((path/"counts.txt").read_text().strip()=="38,24","counter")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.output)
    verify(args.output)
