"""The same inventory word cannot encode two names. Certify exceptions or withdraw the entire cut."""
import argparse
from pathlib import Path
from unittest.mock import patch
import packed157_runs as wire
from packed157_runs import lab,ref,batch,annotate,check,CHUNKS

EXP=lab.ROOT/"experiments/163"
JOBS={"0A163C":(1024,2,5)}
NAMES=EXP/"Names.java.inc"


def sources():
    return wire.sources()|wire.hashes(Path(__file__),NAMES,EXP/"Name163.java")


def bench(c,arm):
    return ref.replace(wire.bench(c,arm),[
        ("section_ns,decodes\\n","section_ns,decodes,different,exceptions,fallback\\n"),
        ("Packed157.decodes.get()}","Packed157.decodes.get(),Packed157.different,Packed157.exceptionCount,Packed157.fallback}") ])


def build(tmp,a,code):
    dst=tmp/"exceptions"
    dst.mkdir()
    packed,*mixins=wire.FILES
    src=ref.generated(dst,packed,[
        ("    static void reset() {","    static void reset() {\n        different=exceptionCount=fallback=0;"),
        ("        int n=live/CHUNKS157;","        if (unknown) { fallback++; return positions; }\n        int n=live/CHUNKS157;"),
        ("            if (types[role]==null) {","            if (types[role]==null && !changed.contains(p)) {"),
        ("        byte[] data=new byte[Math.addExact(5,Math.multiplyExact(size,n))];",'''        int bytes=Math.addExact(5,Math.multiplyExact(size,n));
        Map<BlockPos,Pattern> extra=new HashMap<>();
        for (var p:changed) {
            Pattern original=types[(p.getY()-base)%5];
            Pattern named=new Pattern(chunk.getBlockEntityNbtForSaving(p,registry));
            check(named.slots==original.slots,"inventory changed outside scope");
            bytes=Math.addExact(bytes,named.body.length-original.body.length);
            extra.put(p,named);
        }
        byte[] data=new byte[bytes];'''),
        ("            Pattern t=types[role];",'''            Pattern t=extra.getOrDefault(p,types[role]);
            if (t!=types[role]) {
                exceptionCount++;
                // Serialize the unsafe hypothesis without inserting it in a real save.
                byte[] unsafe=new byte[types[role].body.length];
                types[role].emit(unsafe,0,p);
                if (!Arrays.equals(unsafe,t.body)) different++;
            }'''),
        ("    static void probe(ServerLevel level) {",NAMES.read_text(encoding="utf8")+"\n    static void probe(ServerLevel level) {"),
        ('''                var tag=Cut128.encode(level,level.getChunk(0,0));
                check(tag.get("block_entities") instanceof Frozen,"missed witness");
                snapshots.put("k"+step,tag.get("block_entities"));
                probes++;''',"                cut(level);")])
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        return jar(folder,mod,[*java,EXP/"Name163.java"],[*hooks,"Name163"])
    with patch.object(wire,"FILES",[src,*mixins]),patch.object(ref,"jar",wrapper):
        return wire.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        wire.small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
