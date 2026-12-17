"""Same count and contents, different initial hopper clocks, no changes to the requested transfers."""
import argparse
import hashlib
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import unit106_runs as base
from unit106_runs import lab,f,ref,check,h,costs,SIZES
from marathon90_runs import s

EXP=lab.ROOT/"experiments/112"
N=61440
MODES={"S":"single","G":"group","L":"aligned"}
JOBS=[f"{i}A112{a}" for i,t in enumerate(("LSG","SGL","GLS")) for a in t]
original=base.bench


def sources():
    return base.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def plan(job):
    return [(MODES[job[-1]],N,121,528)]


def variant(job):
    return "global"


def bench(arm):
    return ref.replace(original("C"),[
        ("step>=121 && (step-121)%40","step<521 && step>=121 && (step-121)%40"),
        ("static int live;","static int live;\n    static final int[] offsets=new int[8];"),
        ("long approval=","""for (int i=0;i<live;i++) {
            int offset=switch(phase.name) {
                case "single" -> i==0 ? 1 : 0;
                case "group" -> i/(live/8);
                default -> 0;
            };
            offsets[offset]++;
            if (offset!=0) ((Pipe100)(Object)hoppers[i]).chronon$step(level.getGameTime(),1+offset);
        }
        long approval="""),
        ("boolean due=step>=16 && step%8==0;","boolean due=step>=16;"),
        ("(due?phase.n:0)","(due?offsets[step%8]:0)") ])


def hashes():
    return base.hashes() | {"offsets":hashlib.sha256(bench("C").encode()).hexdigest()}


def build(tmp,a,arm):
    with patch.object(base,"bench",bench):
        return base.build(tmp,a,"C")


def sizes(mode):
    if mode=="aligned":
        return [N]+[0]*7
    if mode=="single":
        return [N-1,1]+[0]*6
    check(mode=="group","mode")
    return [N//8]*8


@lru_cache(None)
def digest(mode,phase):
    value=1
    for i in range(N):
        bucket=(i//(N//8) if mode=="group" else int(mode=="single" and i==0))
        if bucket==phase:
            p=(i%32*2<<38)|(i//32%32*2<<12)|(5+5*(i//1024))
            value=(31*(31*value+p)+p)%(1<<64)
    return value if value<1<<63 else value-(1<<64)


def counters(k,mode):
    counts=dict(made=0,hits=0,fast=0,skipped=0,pipe=0,raw=0,empty=0)
    pending=N*64
    for offset,size in enumerate(sizes(mode)):
        t=k-offset
        sync=t>=0 and t%8==0
        made=size*int(sync and t>=16)
        first=size*int(sync and t<512)
        push=size*int(sync and 8<=t<=512)
        counts["made"]+=made
        counts["hits"]+=size+made
        counts["fast"]+=size*int(sync and 8<=t<512)
        counts["skipped"]+=size*int(9<=t<=520)+3*push+made
        counts["pipe"]+=first+size*int(sync and t<=512)
        counts["raw"]+=2*first
        counts["empty"]+=size*int(t==512 or t>=520)
        pending-=size*max(0,t//8-1)
    counts["store"]=2*counts["made"]
    return counts,pending


def verify_common(r,k,mode,counts,step):
    made=counts["made"]
    check(r["phase"]==mode and r["t"]==k-121 and r["tick"]==60+k and
          r["reused"]==3*made and r["attempts"]==r["made"]==made and r["added"]==0
          and r["order"]==(digest(mode,k%8) if made else 1),"phase")
    check(r["levels"]==(3 if k<241 else 1) and r["mode"]==1 and r["label"]==ord("C") and
          r["signals"]==r["calls"]==0 and r["wall_ns"]>=r["blocks_ns"]>0 and r["cpu1"]>=r["cpu0"]>=0
          and 0<=r["writes"]<=min(16,r["dirty"]),"clocks")
    if step:
        check(r["begin_ns"]>=step["begin_ns"]+step["wall_ns"],"overlap")


def annotated(rows,job):
    mode=plan(job)[0][0]
    check(len(rows)==528,"length")
    for k,r in enumerate(rows):
        counts,pending=counters(k,mode)
        verify_common(r,k,mode,counts,rows[k-1] if k else None)
        bulk=k%8 if mode=="aligned" and 8<k<512 else 0
        if bulk:
            counts.update(hits=0,skipped=0)
        check(r["bulk"]==bulk and r["turns"]==(0 if bulk else 2*N) and
              r["dirty"]==(16 if bulk else sum(counts[t] for t in ("pipe","raw","skipped","store")))
              and all(r[t]==v for t,v in counts.items()),"witness "+str(k))
        yield dict(r,size=N,step=k,pending=pending)


def collect(out,jobs,stages,source,generated,compile_jar,verify):
    meta=f.base.config(jobs)
    meta.update(sources=source,generated=generated,plans={j:stages(j) for j in jobs},warnings={},costs={})
    out.mkdir(parents=True,exist_ok=False)
    import tempfile
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        snapshot,old=f.base.setup(tmp)
        a=old["A"]
        jars=compile_jar(tmp,a)
        jars["A"]=a
        meta["jars"]={k:lab.digest(jar) for k,jar in jars.items()}
        with patch.object(f,"SIZES",SIZES):
            for job in jobs:
                meta["warnings"][job]=s.execute(tmp,snapshot,jars,job,out,stages,lambda rows,j:list(verify(rows,j)))
                meta["costs"][job]=costs(job)
    f.base.finish(meta,out)


def run(out):
    def shared(tmp,a):
        jar=build(tmp,a,"C")
        return {k:jar for k in MODES}
    collect(out,JOBS,plan,sources(),hashes(),shared,annotated)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
