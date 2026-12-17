"""Paired physical cohorts for one straggler and eight evenly populated phases."""
import argparse
import hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import reach112_runs as drift
import switch113_runs as split
from reach112_runs import check,lab,h,ref,N

EXP=lab.ROOT/"experiments/114"
JOBS=[f"{i}A114{mode}{k}" for i,order in enumerate(("CP","PC","CP"))
      for mode in ("SG" if i!=1 else "GS") for k in order]


def plan(j):
    return drift.plan(j[:-1])


def variant(j):
    return "global" if j[-1]=="P" else "groups"


def sources():
    return drift.sources() | split.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def hashes():
    return drift.hashes() | {"code":hashlib.sha256(drift.bench("C").encode()).hexdigest()}


def jars(tmp,a):
    left=tmp/"left"
    right=tmp/"right"
    left.mkdir()
    right.mkdir()
    p=drift.build(left,a,"C")
    # The group generator delegates to the original generator. Replace only the builder's view.
    orbit=drift.base.prev.orbit
    grouped=SimpleNamespace(d=orbit.d,HOOKS=orbit.HOOKS,generated=split.generated)
    with patch.object(drift.base.prev,"orbit",grouped):
        c=drift.build(right,a,"C")
    return dict(P=p,C=c)


def hot(k,mode):
    # The first ordinary setCooldown at depletion revokes all later groups.
    if k>=512:
        return 0
    def ready(offset):
        t=k-offset
        return 8<t<512 and t%8!=0
    if mode=="single":
        return (N//512-1)*int(ready(0))
    check(mode=="group","mode")
    return (N//4096)*sum(ready(o) for o in range(8))


def annotated(rows,j):
    if j[-1]=="P":
        yield from drift.annotated(rows,j[:-1])
        return
    mode=plan(j)[0][0]
    check(len(rows)==528,"length")
    for k,r in enumerate(rows):
        counts,pending=drift.counters(k,mode)
        drift.verify_common(r,k,mode,counts,rows[k-1] if k else None)
        groups=hot(k,mode)
        counts["hits"]-=512*groups
        counts["skipped"]-=512*groups
        dirty=sum(counts[key] for key in ("pipe","raw","skipped","store"))+8*groups
        check(r["bulk"]==groups and r["turns"]==2*(N-512*groups) and
              r["dirty"]==dirty and all(r[key]==v for key,v in counts.items()),"cohort "+str(k))
        yield dict(r,size=N,step=k,pending=pending)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    drift.collect(parser.parse_args().output,JOBS,plan,sources(),hashes(),jars,annotated)
