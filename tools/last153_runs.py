"""Remove the final-item fallback. Check physical dispatch counts without adapting any record."""
import argparse
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch
import stream152_runs as stream
from stream152_runs import lab,ref,batch,check,prior

EXP=lab.ROOT/"experiments/153"
JOBS={"0A153C":(1024,2,5)}
CHUNKS=16


def sources():
    return stream.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(c,arm):
    return stream.bench(c,arm)


def adapt(tmp,a,code,build):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        path=folder/"last"
        path.mkdir()
        target=stream.STREAM
        check(java.count(target)==1,"stream")
        src=ref.generated(path,target,[
            ("if (stock==1) { release(); return false; }","// Even the last item follows the ordered commit."),
            ('check(n>=1 && item.is(Items.COBBLESTONE)', '''if (n==0) {
            check(item==ItemStack.EMPTY,"last withdrawal");
            reads++;
            return;
        }
        check(n>=1 && item.is(Items.COBBLESTONE)'''),
            ("            Series149.moved++;","""            if (stock==1) {
                var former=source(i).set(0,ItemStack.EMPTY);
                check(plain(former),"missing last input");
                drained++;
            }
            Series149.moved++;""")])
        return jar(folder,mod,[src if p==target else p for p in java],hooks)
    with patch.object(ref,"jar",wrapper):
        return build(tmp,a,code)


def build(tmp,a,code):
    return adapt(tmp,a,code,stream.build)


@lru_cache(None)
def order(n,depth,floor):
    value=1
    for y in range(floor,floor+5*(n//(32*depth)),5):
        for z in range(0,2*depth,2):
            for x in range(0,64,2):
                pos=(x<<38)|(z<<12)|(y&4095)
                value=(961*value+32*pos)%(1<<64)
    return value if value<1<<63 else value-(1<<64)


def checked(rows,c,chunks):
    n,stacks,floor=c
    depth=chunks*2
    end=512*stacks
    check(len(rows)==end+9 and n%(32*depth)==0,"fixture")
    for k,r in enumerate(rows):
        due=16<=k and k%8==0
        push=8<=k<=end and k%8==0
        pull=k<end and k%8==0
        active=16<=k<end and k%8==0
        bulk=k%8 if 8<k<end else 0
        adds=n*int(0<k<end and k%512==0)
        series,streamed=r["series"],r["dense"]
        check(0<=streamed<=series<=1,"strategy")
        fused=series and active and (streamed or k%512!=504)
        check((r["tick"],r["phase"],r["t"])==(k+60,"refill",k-121) and
              r["attempts"]==r["made"]==n*due and r["order"]==order(n*due,depth,floor)
              and r["added"]==64*adds,"events and supply "+str(k))
        check(r["moved"]==n*fused and r["marks"]==chunks*fused and
              r["views"]==6*due and r["scans"]==int(streamed and (k==16 or bool(adds))) and
              r["drained"]==n*int(streamed and k%512==504) and
              r["synced"]>=14*int(streamed and fused) and (streamed or r["synced"]==0),"cohort")
        check(r["levels"]==(3 if k<241 else 1) and r["wall_ns"]>=r["blocks_ns"]>0 and
              r["cpu1"]>=r["cpu0"] and min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin",
                "qout","done","saves","encodes","encode_ns","completed"))>=0 and
              r["issued"]>=r["completed"] and r["failed"]==r["calls"]==r["signals"]==0 and
              r["mode"]==1 and r["label"]==ord("C"),"timing")
        if chunks>16:
            check(r["ticking"]==chunks and 0<=r["target_done"]<=r["target_issued"]<=r["issued"],"chunks")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and all(r[key]>=p[key] for key in
                  (("issued","completed","target_issued","target_done") if chunks>16 else ("issued","completed"))),"order")
        dispatch=0 if bulk or fused else n
        wanted=dict(turns=2*dispatch,bulk=bulk,reused=3*dispatch*due,fast=dispatch*pull*push,
            hits=dispatch*(1+due),store=2*dispatch*due,skipped=dispatch*(int(k>=9)+3*push+due),
            pipe=dispatch*(pull+int(k%8==0 and k<=end)),raw=2*dispatch*pull+adds,
            empty=n*int(k in (end,end+8)))
        check(all(r[key]==v for key,v in wanted.items()),"actual host work "+str(k))
        check(r["dirty"]==sum(wanted[key] for key in ("pipe","raw","skipped","store"))+
              chunks*int(bool(bulk or fused)) and 0<=r["writes"]<=min(chunks,r["dirty"]),"dirty")
        yield dict(r,step=k,size=n,pending=n*(64*min(stacks,1+k//512)-max(0,k//8-1)))


def annotate(rows,c):
    return checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
