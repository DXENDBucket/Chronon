"""Same certified 512-station grouping on both sides. Only C defers object stores."""
import argparse
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import interval125_runs as interval
import load114_runs as prior
from load114_runs import drift,lab,check

EXP=lab.ROOT/"experiments/126"
JOBS=[f"{i}A126{mode}{arm}" for i,order in enumerate(("PC","CP","PC"))
      for mode in ("LG" if i!=1 else "GL") for arm in order]
plan=prior.plan
hashes=prior.hashes


def sources():
    return prior.sources() | interval.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def variant(j):
    return "interval" if j.endswith("C") else "writeback"


def jars(tmp,a):
    orbit=drift.base.prev.orbit
    jars={}
    for k in "PC":
        path=tmp/k
        path.mkdir()
        generate=(lambda folder:interval.generate(folder,False)) if k=="C" else prior.split.generated
        hooks=orbit.HOOKS+(["Work125","View125"] if k=="C" else [])
        grouped=SimpleNamespace(d=orbit.d,HOOKS=hooks,generated=generate)
        with patch.object(drift.base.prev,"orbit",grouped):
            jars[k]=drift.build(path,a,"C")
    return jars


def annotated(rows,j):
    mode=plan(j)[0][0]
    check(len(rows)==528,"run length")
    for k,r in enumerate(rows):
        counts,pending=drift.counters(k,mode)
        drift.verify_common(r,k,mode,counts,rows[k-1] if k else None)
        groups=(drift.N//512*int(8<k<512 and k%8!=0) if mode=="aligned" else prior.hot(k,mode))
        for field in ("hits","skipped"):
            counts[field]-=512*groups
        dirty=sum(counts[key] for key in ("pipe","raw","skipped","store"))+8*groups
        check(r["bulk"]==groups and r["turns"]==2*(drift.N-512*groups) and
              r["dirty"]==dirty and all(r[key]==v for key,v in counts.items()),"phase "+str(k))
        yield dict(r,size=drift.N,step=k,pending=pending)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    drift.collect(parser.parse_args().output,JOBS,plan,sources(),hashes(),jars,annotated)
