"""Alternate the range path with and without the closed two-stage drain, same heap and warmup."""
import sys
from pathlib import Path

import drain170_runs as tail
import mutate166_runs as prior
from mutate166_runs import lab,LAYOUT,CHUNKS,hashes,route

EXP=lab.ROOT/"experiments/171"
JOBS={f"{i}A171{a}":(272384,2,-58) for i,order in enumerate(("PC","CP","PC")) for a in order}


def sources():
    return prior.sources()|tail.sources()|hashes(Path(__file__))


def bench(c,arm):
    code=tail.enable(prior.bench(c,"C"),arm=="C")
    # Charge a real completion fence to the final tick in both JVMs. Keep the original audit too.
    return tail.ref.replace(code,[
        ("tail170,pipe_exit,press_exit,wire","tail170,pipe_exit,press_exit,fence_pending,target_pending,fence_ns,wire"),
        ("Stream152.pressExit,PACK157","Stream152.pressExit,pending171,target171,wait171,PACK157"),
        ("        long end=System.nanoTime();","""        long wait171=0;
        int pending171=0,target171=0;
        if (step+1==phase.length) {
            long begin171=System.nanoTime();
            pending171=Writes107.issued-Writes107.done.get();
            target171=Wide143.issued-Wide143.completed.get();
            while (Writes107.done.get()!=Writes107.issued || Wide143.completed.get()!=Wide143.issued) {
                check(Writes107.failed.get()==0 && System.nanoTime()-begin171<30000000000L,
                    "write fence "+Writes107.done.get()+"/"+Writes107.issued+" target "+
                    Wide143.completed.get()+"/"+Wide143.issued+" failed "+Writes107.failed.get());
                java.util.concurrent.locks.LockSupport.parkNanos(100000L);
            }
            Wide143.drain();
            wait171=System.nanoTime()-begin171;
        }
        long end=System.nanoTime();""")])


def build(tmp,a,code):
    return tail.adapt(tmp,a,code,prior.build)


def annotate(rows,c):
    for k,r in enumerate(rows):
        if k==len(rows)-1:
            tail.check(r["issued"]==r["completed"] and r["target_done"]==r["target_issued"] and
                       0<r["fence_ns"]<=r["wall_ns"]-r["blocks_ns"] and
                       0<=r["fence_pending"]<=r["issued"] and 0<=r["target_pending"]<=r["target_issued"],"write fence")
        else:
            tail.check(r["fence_pending"]==r["target_pending"]==r["fence_ns"]==0,"early fence")
    yield from tail.checked(rows,c,CHUNKS)


if __name__=="__main__":
    prior.run(sys.modules[__name__])
