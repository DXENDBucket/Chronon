"""One stack per line. Keep all 45 measured cycles in the simultaneous push-pull regime."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import drain89_runs as x
from drain89_runs import lab,ref,check,h,s,f

EXP=lab.ROOT/"experiments/90"
SIZES=(61440,)
JOBS=[f"{i}A90{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
# Experiment 89 failed to improve either size consistently.
PULL=False
STATIC=x.STATIC
STEPS=521


def sources():
    return x.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def plan(job):
    return [("full",SIZES[0],121,STEPS)]


def bench(arm):
    code=x.d.a.bench("P") if arm=="P" else x.bench("C" if PULL else "P")
    return ref.replace(code,[
        ("Items.COBBLESTONE,23","Items.COBBLESTONE,64"),
        ("int expected=23;","int expected=64;"),
        ("step>=73 && (step-73)%40","step>=121 && (step-121)%40"),
        ("step==72 || step>=73 && (step-72)%40","step==120 || step>=121 && (step-120)%40")])


def hashes():
    return x.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def build(tmp,a,arm):
    folder=tmp/("full"+arm)
    if arm=="C":
        return x.tuned(folder,a,bench("C"),PULL,STATIC)
    folder.mkdir()
    path=folder/"Bench49.java"
    path.write_text(bench("P"),encoding="utf8",newline="\n")
    return ref.jar(folder,a,[path,h.host.JAVA[1],s.PRESSURE],["Tick49","Level49"])


def witness(r,k,n):
    first=int(k%8==0 and k<512)
    push=int(k%8==0 and 8<=k<=512)
    success=int(k%8==0 and k<=512)
    made=r["made"]
    check(r["mode"]==1 and r["label"]==ord("C") and r["hits"]==n+made,"power")
    check(r["store"]==2*made and r["skipped"]==n*(int(k>=9)+3*push)+made,"machine marks")
    check(r["empty"]==n*int(k in (512,520)),"empty")
    check(r["pipe"]==n*(first+STATIC*success) and r["raw"]==n*2*first,"transit marks")
    check(r["via"]==n*first if PULL else "via" not in r,"source pulls")


def annotated(rows,job):
    name,n,warm,length=plan(job)[0]
    check(len(rows)==length,"row count")
    for k,r in enumerate(rows):
        made=n*int(k>=16 and k%8==0)
        check((r["tick"],r["t"],r["phase"])==(60+k,k-warm,name),"timeline")
        check(r["levels"]==(3 if k<241 else 1) and r["wall_ns"]>=r["blocks_ns"]>0 and
              r["cpu1"]>=r["cpu0"]>=0 and min(r[a] for a in
              ("qin","qout","done","saves","begin_ns","alloc_B","heap_B"))>=0,"clocks")
        if k:
            check(r["begin_ns"]>=rows[k-1]["begin_ns"]+rows[k-1]["wall_ns"],"overlap")
        check(r["made"]==r["attempts"]==made and r["order"]==s.order(made) and
              r["added"]==r["signals"]==r["calls"]==0,"commit")
        if job[-1]=="C":
            witness(r,k,n)
        else:
            check("pipe" not in r and "label" not in r,"control")
        yield dict(r,step=k,pending=n*(64-max(0,k//8-1)),size=n)


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
