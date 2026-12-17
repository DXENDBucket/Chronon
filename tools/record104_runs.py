"""Measure a single host change against the previous certified build."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import slots101_runs as prev
from slots101_runs import lab,ref,h,check,f,SIZES,plan,costs
import orbit103_runs as orbit

JAVA=[orbit.EXP/"runs/manifest.json"]

EXP=lab.ROOT/"experiments/104"
JOBS=[f"{i}A104{a}" for i,pair in enumerate(["CP","PC","CP"]) for a in pair]


def sources():
    return prev.sources() | orbit.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                for p in (Path(__file__),*JAVA)}


def hashes():
    return prev.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


original=prev.bench


def bench(arm):
    code=original("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Delta100.hits=0;","Delta100.hits=0; Phase103.bulk=0;"),
        ("writes,fast\\n","writes,fast,bulk\\n"),
        ("Delta100.hits}","Delta100.hits,Phase103.bulk}")])


def build(tmp,a,arm):
    folder=tmp/("record"+arm)
    folder.mkdir()
    if arm=="P":
        return prev.build(folder,a,"C")
    target=orbit.d
    files=[*orbit.generated(folder),*target.JAVA[1:]]
    with patch.object(prev.prev,"bench",bench),patch.multiple(target,JAVA=files,
            HOOKS=[*target.HOOKS,"Clock100",*orbit.HOOKS]):
        return prev.prev.build(folder,a,"C")


ordinary=orbit.d.old.d


def witness(r,k,n):
    phase=k%8 if 8<k<512 else 0
    check(r["bulk"]==phase and r["turns"]==(0 if phase else 2*n),"actual dispatch")
    if phase:
        check(r["mode"]==1 and r["label"]==ord("C") and all(r[a]==0 for a in (
            "hits","skipped","store","pipe","raw","fast","empty")) and r["dirty"]==16,"quiet")
    else:
        full(r,k,n)
        check(r["dirty"]==sum(r[a] for a in ("skipped","store","pipe","raw")) and
              r["fast"]==n*int(k%8==0 and 8<=k<512),"turn")
    check(0<=r["writes"]<=min(16,r["dirty"]),"writes")


full=ordinary.witness


def annotated(rows,job):
    if job[-1]=="P":
        yield from prev.annotated(rows,job[:-1]+"C")
        return
    with patch.object(ordinary,"witness",witness):
        yield from ordinary.annotated(rows,job)


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
