"""Flush at a shared in-progress phase, continue, and cold start twice from one pre-shutdown copy."""
import argparse
import hashlib
from pathlib import Path
import tempfile
from unittest.mock import patch

import orbit103_runs as orbit
import era105_runs as era
import persist85_report as saved
from orbit103_runs import lab,ref,fast,view,d,h,check

EXP=lab.ROOT/"experiments/116"
JAVA=EXP/"Bench49.java"
JOBS=["0A116P","0A116C","1A116P","1A116C"]
SLOTS=[z*32+x for z in range(4) for x in range(4)]


def sources():
    files=[Path(__file__),JAVA,Path(saved.__file__),Path(saved.nbt.__file__)]
    return era.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def plan(j):
    cold=j[0]=="1"
    return [(("resume" if cold else "live")+j[-1],1024,0,27 if cold else 41)]


def bench():
    return JAVA.read_text(encoding="utf8")


def core(folder,enabled):
    files=orbit.core(folder,enabled)
    path=folder/"Term95.java"
    code=ref.replace(path.read_text(encoding="utf8"),[
        ("if (level!=world || !active", "Bench49.observe(level,list); if (level!=world || !active")])
    path.write_text(code,encoding="utf8",newline="\n")
    return files


def validate(rows,j):
    first=13 if j[0]=="1" else 0
    check(len(rows)==(41-first)*1024 and all((r["step"],r["id"])==(first+i//1024,i%1024)
        for i,r in enumerate(rows)),"ordering")
    for r in rows:
        amounts=[r[key] for key in ("source","hopper","input","out")]
        check(sum(amounts)==6 and min(amounts)>=0 and 0<=r["progress"]<=8 and
              ((r["input"]==0 and r["progress"]==0) or r["input"]>0),"per-cell state")


def tree(path):
    return hashlib.sha256(repr(sorted(lab.manifest(path).items())).encode()).hexdigest()


def run(out):
    base=view.f.base
    meta=base.config(JOBS)
    meta.update(plans={j:plan(j) for j in JOBS},sources=sources(),copies={},regions={})
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        source,old=base.setup(tmp)
        a=old["A"]
        with patch.object(fast.flow,"core",core):
            probe=view.build(tmp,a,bench(),[*d.JAVA[1:],*view.JAVA,*era.JAVA],
                             [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105"])
        meta["jars"]={"A":lab.digest(a),"probe":lab.digest(probe)}
        checkpoint=tmp/JOBS[1]/"checkpoint"
        for j in JOBS:
            cold=j[0]=="1"
            work=tmp/j
            work.mkdir()
            original=checkpoint if cold else source
            if cold:
                check(tree(original)==meta["copies"][JOBS[1]],"same source")
            with patch.object(h.host,"plan",plan),patch.object(h.host,"validate",validate):
                h.host.execute(work,original,{"A":a,"time":probe},j,out)
            if not cold:
                snapshot=work/"checkpoint"
                meta["copies"][j]=tree(snapshot)
                region=snapshot/"region/r.0.0.mca"
                meta["regions"][j]=lab.digest(region)
                raw=saved.nbt.region(region.read_bytes())
                for slot in SLOTS:
                    (out/f"{j}-{slot}.bin").write_bytes(raw[slot])
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
