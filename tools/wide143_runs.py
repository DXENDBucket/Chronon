"""Extend experiment 137's C path to 32 forced chunks and two full physical stacks per line."""
import argparse
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import batch107_runs as batch
import ceiling137_runs as old
from ceiling137_runs import lab,ref,check

EXP=lab.ROOT/"experiments/143"
WIDE=EXP/"Wide143.java"
CX,CZ=4,8
CHUNKS=CX*CZ
PLANE=64*CHUNKS
JOBS={f"{i}A143C":(PLANE*h,2,-58) for i,h in enumerate((48,76))}


def sources():
    return old.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),WIDE)}


def plan(config):
    n,stacks,floor=config
    check(n%PLANE==0 and PLANE<=n<=76*PLANE and stacks==2 and floor==-58,"layout")
    return ("refill",n,121,1033)


def bench(config,arm):
    plan(config)
    check(arm=="C","only C")
    return ref.replace(old.bench(config,arm),[
        ("if (++age<60) return;","if (++age==1) Wide143.extend(server.overworld());\n        if (age<60) return;"),
        ("grow(level);","Wide143.loaded(level);\n        grow(level);\n        Wide143.geometry(level);"),
        ("new BlockPos(2*(i%32),-58+5*(i/1024),2*(i/32%32))",
         "new BlockPos(2*(i%Wide143.WIDTH),-58+5*(i/Wide143.PLANE),2*(i/Wide143.WIDTH%Wide143.DEPTH))"),
        ("Writes107.ns=0;","Wide143.visited=0; Writes107.ns=0;"),
        ("avoided,cycled\\n","avoided,cycled,ticking,target_issued,target_done\\n"),
        ("Phase103.repeats,cycled}","Phase103.repeats,cycled,Wide143.visited,Wide143.issued,Wide143.completed.get()}"),
        ("audit(server.overworld());","Wide143.loaded(server.overworld()); Wide143.drain(); audit(server.overworld());")])


def build(tmp,a,code):
    jar=ref.jar
    loop=("z<32;z+=8) for (int x=0;x<32;x+=8","z<Wide143.DEPTH;z+=8) for (int x=0;x<Wide143.WIDTH;x+=8")
    target=("(p.x|p.z)<0 || (p.x|p.z)>3","!Wide143.contains(p.x,p.z)")
    changes={
        "Fuse97.java":[("[0,64) squared","[0,64) x [0,128)"),("LevelChunk[16]","LevelChunk[Wide143.COUNT]"),
            ("i<16;i++) chunks[i]=level.getChunk(i%4,i/4)",
             "i<Wide143.COUNT;i++) chunks[i]=level.getChunk(i%Wide143.CX,i/Wide143.CX)"),
            ("(x|z)<0 || (x|z)>3","!Wide143.contains(x,z)"),("x+4*z","x+Wide143.CX*z")],
        "Term95.java":[loop,("level.shouldTickBlocksAt(pos[32*z+x])",
                             "Wide143.ticking(level,pos[Wide143.WIDTH*z+x])")],
        "Phase103.java":[loop,("first+32*z+x","first+Wide143.WIDTH*z+x"),
            ("p.getX()/2+16*p.getZ()+1024*((p.getY()+58)/5)","Wide143.index(p)")],
        "Cut128.java":[target],
        "Writes107.java":[target,("if (Bench49.active)","Wide143.encoded(p);\n        if (Bench49.active)"),
            ("observe(CompletableFuture<Void> f)","observe(net.minecraft.world.level.ChunkPos pos,CompletableFuture<Void> f)"),
            ("issued++;","Wide143.observe(pos,f);\n        issued++;")],
        "Chunks107.java":[("Writes107.observe(f);","Writes107.observe(pos,f);")]}

    def widen(folder,mod,java,hooks):
        dst=folder/"wide"
        dst.mkdir()
        check(all(sum(p.name==name for p in java)==1 for name in changes),"layout sites")
        files=[ref.generated(dst,p,changes[p.name]) if p.name in changes else p for p in java]
        return jar(folder,mod,[*files,WIDE],hooks)

    with patch.object(ref,"jar",widen):
        return old.build(tmp,a,code)


@lru_cache(None)
def order(n):
    # Enumerate world coordinates independently of the Java indexing arithmetic.
    check(n%PLANE==0 and 0<=n<=76*PLANE,"event count")
    h=1
    for y in range(-58,-58+5*(n//PLANE),5):
        for z in range(0,CZ*16,2):
            for x in range(0,CX*16,2):
                p=(x<<38)|(z<<12)|(y&4095)
                h=(31*(31*h+p)+p)%(1<<64)
    return h if h<1<<63 else h-(1<<64)


def annotate(rows,config):
    _,n,warm,length=plan(config)
    check(len(rows)==length,"length")
    for k,r in enumerate(rows):
        due=int(k>=16 and k%8==0)
        added=64*n*int(k==512)
        check((r["tick"],r["t"],r["phase"])==(k+60,k-warm,"refill"),"time")
        check(r["attempts"]==r["made"]==n*due and r["order"]==order(n*due) and r["added"]==added,"production")
        check(r["reused"]==3*r["made"],"bound reads")
        check(r["levels"]==(3 if k<241 else 1) and r["wall_ns"]>=r["blocks_ns"]>0 and
              min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin","qout","done",
                                     "saves","encodes","encode_ns","completed"))>=0 and
              r["cpu1"]>=r["cpu0"] and r["issued"]>=r["completed"] and r["failed"]==0,"clocks")
        check(r["ticking"]==CHUNKS and 0<=r["target_done"]<=r["target_issued"]<=r["issued"],"chunk coverage")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and
                  all(r[key]>=p[key] for key in ("issued","completed","target_issued","target_done")),"monotonic")
        check(r["signals"]==r["calls"]==0 and r["label"]==ord("C") and r["mode"]==1,"authorization")
        phase=k%8 if 8<k<1024 else 0
        check(r["bulk"]==phase and r["turns"]==(0 if phase else 2*n),"shared phase")
        first=int(k%8==0 and k<1024)
        push=int(k%8==0 and 8<=k<=1024)
        success=int(k%8==0 and k<=1024)
        check(r["fast"]==n*first*push and r["empty"]==n*int(k in (1024,1032)),"transfers")
        check(r["hits"]==(0 if phase else n*(1+due)) and r["store"]==2*n*due and
              r["skipped"]==(0 if phase else n*(int(k>=9)+3*push+due)),"progress")
        check(r["pipe"]==n*(first+success) and r["raw"]==n*2*first+added//64,"transit")
        check(r["dirty"]==(CHUNKS if phase else sum(r[t] for t in ("pipe","raw","skipped","store"))) and
              0<=r["writes"]<=min(CHUNKS,r["dirty"]),"dirty")
        pending=n*(64*(1+int(k>=512))-max(0,k//8-1))
        yield dict(r,step=k,size=n,pending=pending)


def run(out,jobs=JOBS):
    with patch.multiple(batch,plan=plan,annotate=annotate):
        old.cargo.collect(out,jobs,sources,bench,build)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
