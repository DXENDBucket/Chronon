"""Keep every line producing at the eight-tick cadence, this time from the top barrel."""
import argparse
from pathlib import Path
from unittest.mock import patch

import frontier69_runs as f
from frontier69_runs import lab,s,ref,h,check

EXP=lab.ROOT/"experiments/82"
SIZES=(16384,61440)
JOBS=[f"{i}A82{arm}" for i,pair in enumerate(f.n.ORDER) for arm in pair]
original_bench=f.bench
original_sources=f.sources


def sources():
    return original_sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def plan(job):
    return [(f"top{n}",n,73,193) for n in SIZES]


def bench(arm):
    return ref.replace(original_bench(arm),[
        ("machines[i].setItem(0,new ItemStack(Items.COBBLESTONE,phase.length/8));",
         "in[i].setItem(0,new ItemStack(Items.COBBLESTONE,23));"),
        ("int expected=feed()?phase.length/16:phase.length/8;","int expected=23;"),
        ("boolean due=feed()?step>0 && step%16==0:step%8==7;","boolean due=step>=16 && step%8==0;"),
        ("if (step==0 || step>=64 && (step-64)%40==0)",
         "if (step==0 || step==9 || step>=73 && (step-73)%40==0)"),
        ("if (step==63 || step>=64 && (step-63)%40==0)",
         "if (step==8 || step==72 || step>=73 && (step-72)%40==0)")])


def witness(r,n,step,made):
    push=int(8<=step<=184 and step%8==0)
    check(r["mode"]==1 and r["label"]==ord("C") and r["hits"]==n+made and r["store"]==2*made,
          "power and output")
    check(r["empty"]==n*(step in (184,192)),"real extraction")
    progress=n*(step>=9)
    supplied=r["skipped"]-progress-made
    check((supplied==0 if not push else supplied>=n and supplied%n==0),"progress and real insertion")
    return supplied//n


def annotated(rows,job):
    check(len(rows)==len(SIZES)*193,"row count")
    marks=None
    for i,r in enumerate(rows):
        idx,k=divmod(i,193)
        name,n,warm,length=plan(job)[idx]
        made=n*int(k>=16 and k%8==0)
        check((r["tick"],r["t"],r["phase"])==(60+i,k-warm,name),"timeline")
        check(r["levels"]==(3 if i<241 else 1) and r["wall_ns"]>=r["blocks_ns"]>0 and
              r["cpu1"]>=r["cpu0"]>=0 and min(r[a] for a in
              ("qin","qout","done","saves","begin_ns","alloc_B","heap_B"))>=0,"clocks")
        if i:
            check(r["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"overlap")
        check(r["made"]==r["attempts"]==made and r["order"]==s.order(made) and
              r["added"]==r["signals"]==r["calls"]==0,"commit")
        if job[-1]=="C":
            count=witness(r,n,k,made)
            if count:
                if marks is None:
                    marks=count
                check(marks==count,"insertion marks changed")
        pending=n*(23-max(0,k//8-1))
        yield dict(r,step=k,pending=pending,size=n)


def bind():
    return patch.multiple(f,SIZES=SIZES,JOBS=JOBS,bench=bench,sources=sources,plan=plan,annotated=annotated)


def run(out):
    with bind():
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
