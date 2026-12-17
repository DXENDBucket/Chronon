"""Bind already-loaded chunks, always consulting the current dirty bit on an eligible mark."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import term95_runs as prev
from term95_runs import lab,ref,h,check,f,SIZES,plan,costs

EXP=lab.ROOT/"experiments/97"
JOBS=[f"{i}A97{a}" for i,pair in enumerate(("PC","CP","PC")) for a in pair]
JAVA=EXP/"Fuse97.java"
flow=prev.old.d.x.flow


def sources():
    return prev.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (Path(__file__),JAVA)}


def bound(code):
    return ref.replace(code,[
        ("Flow83.reset();","Flow83.reset(); Fuse97.reset();"),
        ("Term95.attach(","Fuse97.bind("+("level); " if "Term95.attach(level" in code else "w); ")+"Term95.attach(")])


original=prev.bench


def bench(arm):
    code=original("C")
    if arm=="P":
        return code
    return ref.replace(bound(code),[
        ("pipe,raw,turns\\n","pipe,raw,turns,dirty,writes\\n"),
        ("Term95.turns}","Term95.turns,Fuse97.calls,Fuse97.writes}")])


def generated():
    code=flow.generated(True)
    check(code.count("world.blockEntityChanged(")==2,"mark count")
    return {"Epoch67.java":code.replace("world.blockEntityChanged(","Fuse97.mark(world,"),
            "Flow83.java":ref.replace(flow.FLOW.read_text(encoding="utf8"),
                                      [("world.blockEntityChanged(","Fuse97.mark(world,")])}


def core(folder,enabled):
    check(enabled,"mode")
    paths=[]
    for name,code in generated().items():
        path=folder/name
        path.write_text(code,encoding="utf8",newline="\n")
        paths.append(path)
    return [*flow.e.CORE[:-1],*paths,JAVA]


def hashes():
    return prev.hashes() | {k:hashlib.sha256(v.encode()).hexdigest()
               for k,v in (generated() | {a:bench(a) for a in "PC"}).items()}


def build(tmp,a,arm):
    if arm=="P":
        folder=tmp/"control"
        folder.mkdir()
        return prev.build(folder,a,"C")
    with patch.object(prev,"bench",bench),patch.object(flow,"core",core):
        return prev.build(tmp,a,"C")


def annotated(rows,job):
    for r in prev.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            marks=sum(r[k] for k in ("skipped","store","pipe","raw"))
            check(r["dirty"]==marks and 0<=r["writes"]<=min(16,marks),"dirty")
        else:
            check("dirty" not in r,"control")
        yield r


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
