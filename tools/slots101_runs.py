"""Measure a single host change against the previous certified build."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import fuse97_runs as prev
from fuse97_runs import lab,ref,h,check,f,SIZES,plan,costs
import delta100_runs as delta

JAVA=[delta.EXP/"runs/manifest.json"]

EXP=lab.ROOT/"experiments/101"
JOBS=[f"{i}A101{a}" for i,pair in enumerate(["PC","CP","PC"]) for a in pair]


def sources():
    return prev.sources() | delta.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                for p in (Path(__file__),*JAVA)}


def hashes():
    return prev.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


original=prev.bench


def bench(arm):
    code=original("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Fuse97.reset();","Fuse97.reset(); Delta100.hits=0;"),
        ("dirty,writes\\n","dirty,writes,fast\\n"),
        ("Fuse97.calls,Fuse97.writes}","Fuse97.calls,Fuse97.writes,Delta100.hits}")])


def build(tmp,a,arm):
    folder=tmp/("slots"+arm)
    folder.mkdir()
    if arm=="P":
        return prev.build(folder,a,"C")
    path=folder/"Term95.java"
    path.write_text(delta.term(),encoding="utf8",newline="\n")
    target=prev.prev
    files=[path,*target.JAVA[1:],*delta.JAVA]
    with patch.object(prev,"bench",bench),patch.multiple(target,JAVA=files,HOOKS=[*target.HOOKS,"Clock100"]):
        return prev.build(folder,a,"C")


def annotated(rows,job):
    for r in prev.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            k=r["step"]
            check(r["fast"]==r["size"]*int(k%8==0 and 8<=k<512),"turns")
        else:
            check("fast" not in r,"control")
        yield r


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
