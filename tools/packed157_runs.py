"""Freeze the native block-entity list at the existing serialization point; compare every byte."""
from pathlib import Path
import argparse
from unittest.mock import patch
import deep155_runs as small
from last153_runs import lab,batch,ref,check,checked

EXP=lab.ROOT/"experiments/157"
CHUNKS=16
JOBS={"0A157C":(1024,2,5)}
FILES=[EXP/(name+".java") for name in ("Packed157","Section157","Backing157")]


def hashes(*paths):
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in paths}


def sources():
    return small.sources()|hashes(Path(__file__),*FILES)


def enable(text,chunks,arm,shadow=False):
    flags=f"static final int CHUNKS157={chunks};\n    static final boolean PACK157={str(arm=='C').lower()},METER157={str(arm!='U').lower()},SHADOW157={str(shadow).lower()};"
    return ref.replace(text,[
        ("static final boolean DENSE=true",flags+"\n    static final boolean DENSE=true"),
        ("Stream152.begin();","Stream152.begin(); Packed157.reset();"),
        ("if (!active) return;\n        long end=System.nanoTime();",
         "if (!active) return;\n        Packed157.probe(server.overworld());\n        long end=System.nanoTime();"),
        ("scans,drained,synced\\n","scans,drained,synced,wire,meter,packed,records,logical,output,compared,probes,payload,encode_B,encode_cpu,section_ns,decodes\\n"),
        ("Stream152.drained,Stream152.reads}","""Stream152.drained,Stream152.reads,PACK157?1:0,METER157?1:0,
                Packed157.packed,Packed157.records,Packed157.logical,Packed157.output,Packed157.compared,
                Packed157.probes,Packed157.payload,Packed157.allocated,Packed157.threadNs,
                Packed157.sectionNs,Packed157.decodes.get()}"""),
        ("Writes107.finish();","Packed157.finish(); Writes107.finish();")])


def bench(c,arm):
    return enable(small.bench(c,"C"),CHUNKS,arm,True)


def adapt(tmp,a,code,base):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"freeze"
        dst.mkdir()
        cut,=[p for p in java if p.name=="Cut128.java"]
        path=ref.generated(dst,cut,[
            ("Palette124.active=true;","Palette124.active=true; Packed157.open(level);"),
            ("            hits+=Palette124.hits;",'''            if (Bench49.PACK157 && !(tag.get("block_entities") instanceof ListTag))
                throw new AssertionError("block entities missing");
            hits+=Palette124.hits;'''.replace("instanceof ListTag","instanceof net.minecraft.nbt.ListTag")),
            ("Palette124.reset();","Packed157.close(); Palette124.reset();")])
        return jar(folder,mod,[*[path if p==cut else p for p in java],*FILES],[*hooks,"Backing157","Section157"])
    with patch.object(ref,"jar",wrapper):
        return base(tmp,a,code)


def build(tmp,a,code):
    return adapt(tmp,a,code,small.build)


def annotate(rows,c):
    return checked(rows,c,CHUNKS)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
