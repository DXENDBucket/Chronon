"""Test only the fixed, new-world writer set after a complete shadow run."""
import csv
from pathlib import Path
import shutil

import scout256_runs as prev
import blank262_runs as proof
from scout256_runs import base,lab,modified,nbt

EXP=lab.ROOT/"experiments/263"
JOBS="0SM 0BM 0EM 1EM 1BM 2BM 2EM".split()


def sources():
    return prev.sources()|proof.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                               for p in (EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Scout());",
                       'vm.addTransformer(new Scout());Blank.install(vm,mode,new File("proof.csv"));')]
    }),proof.JAVA]


def validate(j,rows):
    if j[1]=="B":
        base.check(not rows,"unwanted proof")
        return
    base.check(rows and all(r["mode"]==j[1] and int(r["aborted"])==int(r["workerSuspect"])==0 for r in rows),
               "writer set not certified")
    for r in rows:
        eligible=int(r["eligible"])
        base.check(int(r["skip"])==int(j[1]=="E")*eligible and
                   (not eligible or (int(r["old"])==0 and r["reason"]=="blank" and not int(r["seen"]))),
                   "wrong certificate")


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    target=out/f"{j}-proof.csv"
    shutil.copyfile(home/"proof.csv",target)
    validate(j,list(csv.DictReader(target.open(encoding="ascii"))))
    for i in range(1,8):
        data=(home/f"world/region/r.{i}.0.mca").read_bytes()
        (out/f"{j}-site{i}.bin").write_bytes(nbt.region(data)[0])
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
