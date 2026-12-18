"""Observe every write future and control terminal saves without removing a scheduled write."""
import argparse
import gzip
import json
from pathlib import Path
import re
from unittest.mock import patch

import checkpoint174_meter as osmeter
import terminal171_runs as prev
from terminal171_runs import hashes,lab,route
from expand167_runs import wide
from supply165_runs import ref,check

EXP=lab.ROOT/"experiments/174"
TRACE=EXP/"Trace174.java"
STORE=EXP/"Storage174.java"
COUNTS=(56,64)
ACCESS="""abstract class Chunks107 implements research.line.Trace174.Access {
    @org.spongepowered.asm.mixin.Shadow @org.spongepowered.asm.mixin.Final
    private it.unimi.dsi.fastutil.longs.Long2LongMap chunkSaveCooldowns;
    @org.spongepowered.asm.mixin.gen.Invoker("save")
    public abstract boolean chronon$save174(ChunkAccess c);

    public boolean chronon$checkpoint(ChunkAccess c) {
        long time=System.currentTimeMillis();
        if (!chronon$save174(c)) return false;
        chunkSaveCooldowns.put(c.getPos().toLong(),time+10000L);
        return true;
    }
"""


def build(tmp,a,code):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"trace"
        dst.mkdir()
        changes={
            "Chunks107.java":[("abstract class Chunks107 {",ACCESS),
                ("var f=map.write(pos,data);","long start=research.line.Trace174.track(data);\n        var f=map.write(pos,data);"),
                ("Writes107.observe(pos,f);","Writes107.observe(pos,f,start,System.nanoTime());")],
            "Writes107.java":[("observe(net.minecraft.world.level.ChunkPos pos,CompletableFuture<Void> f)",
                "observe(net.minecraft.world.level.ChunkPos pos,CompletableFuture<Void> f,long begin,long submitted)"),
                ("Wide143.observe(pos,f);\n        issued++;","""int before=Wide143.issued;
        Wide143.observe(pos,f);
        int id=issued++;
        Trace174.record(id,pos,begin,submitted,Wide143.issued!=before);"""),
                ("done.incrementAndGet();","Trace174.done(id);\n            done.incrementAndGet();"),
                ("        world=null;","        Trace174.finish();\n        world=null;")]}
        paths=[ref.generated(dst,p,changes[p.name]) if p.name in changes else p for p in java]
        return jar(folder,mod,[*paths,TRACE,STORE],[*hooks,"Storage174","Region174"])
    with patch.object(ref,"jar",wrapper):
        return prev.build(tmp,a,code)


def extract(folder,jobs,samples):
    traces=folder/"requests"
    traces.mkdir()
    for j in jobs:
        log=(lab.WORK/f"guard49-{j}.log").read_text(encoding="utf8",errors="replace")
        lines=re.findall(r"REQ174 (-?\d+(?:,-?\d+){14})\r?$",log,re.M)
        check(lines,"no request trace "+j)
        lo,ms,hi=map(int,re.findall(r"ANCHOR174 (\d+),(\d+),(\d+)",log)[0])
        base=ms*1000000-(lo+hi)//2
        readings=["begin,end,"+",".join(osmeter.NAMES)]
        for a,b,*values in samples:
            if -2000000000<a-base<hi+2000000000:
                readings.append(",".join(map(str,[a-base,b-base,*values])))
        check(len(readings)>4,"no OS counters")
        (traces/(j+"-os.csv")).write_text("\n".join(readings)+"\n",encoding="ascii",newline="\n")
        text="id,step,kind,x,z,issue,returned,done,enter,file,written,exit,bytes,crc,version\n"+"\n".join(lines)+"\n"
        (traces/(j+".csv.gz")).write_bytes(gzip.compress(text.encode("ascii"),mtime=0))
    marker=folder/"runs/manifest.json"
    meta=json.loads(marker.read_text())
    meta["requests"]=lab.manifest(traces)
    marker.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


class Trial:
    def __init__(self,n):
        check(n in COUNTS,"shape")
        self.CHUNKS=n
        orders=("PC","CP","PC") if n==56 else ("CP",)
        self.JOBS={f"{n}{i}A174{k}":(n*64*76,2,-58) for i,pair in enumerate(orders) for k in pair}

    def LAYOUT(self):
        return patch.multiple(wide,CZ=self.CHUNKS//4,CHUNKS=self.CHUNKS,PLANE=self.CHUNKS*64)

    def sources(self):
        return prev.sources()|hashes(TRACE,STORE,Path(__file__),Path(osmeter.__file__))

    def bench(self,c,arm):
        with self.LAYOUT():
            return ref.replace(prev.bench(c,arm),[
                ("fence_ns,wire","fence_ns,prep_ns,checkpoint_ns,forced,fence_begin,wire"),
                ("wait171,PACK157","wait171,Trace174.prepareNs,Trace174.checkpointNs,Trace174.count,Trace174.barrier,PACK157"),
                ("        long wait171=0;","        Trace174.checkpoint(server.overworld());\n        long wait171=0;"),
                ("long begin171=System.nanoTime();","long begin171=System.nanoTime(); Trace174.barrier=begin171-epoch;")])

    def build(self,tmp,a,code):
        with self.LAYOUT():
            return build(tmp,a,code)

    def annotate(self,rows,c):
        with patch.object(prev,"CHUNKS",self.CHUNKS):
            yield from prev.annotate(rows,c)

    route=staticmethod(route)

    def run(self,folder):
        with self.LAYOUT(),wide.layout(),osmeter.meter(lab.WORK) as samples:
            wide.prev.run(folder/"runs",self)
        extract(folder,self.JOBS,samples)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--chunks",type=int,choices=COUNTS)
    args=parser.parse_args()
    for n in ((args.chunks,) if args.chunks else COUNTS):
        Trial(n).run(args.output/str(n))
