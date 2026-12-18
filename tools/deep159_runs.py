"""Deep155C versus the standard packed list. Timestamp both naturally scheduled saves."""
import argparse
from pathlib import Path
from unittest.mock import patch
import packed157_runs as wire
from packed157_runs import lab,ref,batch,small,CHUNKS,annotate

EXP=lab.ROOT/"experiments/159"
JOBS={f"0A159{k}":(61440,24,5) for k in "CP"}
FILES=[EXP/(s+".java") for s in ("Barrier159","Saves159")]


def sources():
    return wire.sources()|wire.hashes(Path(__file__),*FILES)


def bench(c,arm):
    return ref.replace(wire.enable(small.bench(c,"C"),CHUNKS,arm),[
        ("Packed157.reset();","Packed157.reset(); Barrier159.reset();"),
        ("section_ns,decodes\\n","section_ns,decodes,submit_ns,barrier_ns,barrier_cpu,entered,left,completions,oldest_ns,latest_ns\\n"),
        ("Packed157.decodes.get()}", """Packed157.decodes.get(),Barrier159.submit,Barrier159.elapsed,
                Barrier159.saveCpu,Barrier159.entered,Barrier159.left,Barrier159.completions,
                Barrier159.oldest,Barrier159.latest}""")])


def build(tmp,a,code):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"saves"
        dst.mkdir()
        changes={
            "Chunks107.java":[("var f=map.write(pos,data);","""long stamp=research.line.Barrier159.issue();
        var f=map.write(pos,data);
        research.line.Barrier159.submitted(stamp);""")],
            "Writes107.java":[("issued++;","int id=issued++;"),
                              ("done.incrementAndGet();","Barrier159.done(id); done.incrementAndGet();")]}
        paths=[ref.generated(dst,p,changes[p.name]) if p.name in changes else p for p in java]
        return jar(folder,mod,[*paths,*FILES],[*hooks,"Saves159"])
    with patch.object(ref,"jar",wrapper):
        return wire.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
