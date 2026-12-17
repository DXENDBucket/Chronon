"""Measure a single host change against the previous certified build."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import record104_runs as prev
from record104_runs import lab,ref,h,check,f,SIZES,plan,costs
import era105_runs as era

JAVA=[era.EXP/"runs/manifest.json"]

EXP=lab.ROOT/"experiments/106"
JOBS=[f"{i}A106{a}" for i,pair in enumerate(["PC","CP","PC"]) for a in pair]


def sources():
    return prev.sources() | era.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                for p in (Path(__file__),*JAVA)}


def hashes():
    return prev.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


original=prev.bench


def bench(arm):
    code=original("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Term95.attach(level,live);","Term95.attach(level,live); "+era.BIND),
        ("Phase103.bulk=0;","Phase103.bulk=Era105.Stats.reads=0;"),
        ("fast,bulk\\n","fast,bulk,reused\\n"),
        ("Delta100.hits,Phase103.bulk}","Delta100.hits,Phase103.bulk,Era105.Stats.reads}")])


def build(tmp,a,arm):
    folder=tmp/("unit"+arm)
    folder.mkdir()
    if arm=="P":
        return prev.build(folder,a,"C")
    orbit=prev.orbit
    target=orbit.d
    files=[*orbit.generated(folder),*target.JAVA[1:],*era.JAVA]
    with patch.object(prev.prev.prev,"bench",bench),patch.multiple(target,JAVA=files,
            HOOKS=[*target.HOOKS,"Clock100",*orbit.HOOKS,"Output105"]):
        return prev.prev.prev.build(folder,a,"C")


def annotated(rows,job):
    for r in prev.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            check(r["reused"]==3*r["made"],"actual identity uses")
        else:
            check("reused" not in r,"control")
        yield r


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
