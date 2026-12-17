"""Matched 122 long trace with one interval for the entire closed synchronous cohort and per-cut leaves."""
import argparse
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import depth122_runs as prior
import palette124_runs as leaves
import interval125_runs as interval
from depth122_runs import lab,base
from batch107_runs import ref,check

EXP=lab.ROOT/"experiments/128"
HOOK=EXP/"Cut128.java"
JOBS={"0A128C":(61440,24,5)}


def sources():
    return prior.sources() | interval.sources() | leaves.sources() | {
        p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),HOOK,prior.EXP/"runs/manifest.json")}


def bench(c):
    return ref.replace(prior.bench(c),[
        ("Prefix118.reset();","""Prefix118.reset();
        Phase103.shared=Phase103.expanded=0;
        Cut128.cuts=Cut128.hits=Cut128.miss=0;"""),
        ("prefix,slots\\n","prefix,slots,projected,restored,cuts,learned,repeated\\n"),
        ("Prefix118.reads,Prefix118.skips}","""Prefix118.reads,Prefix118.skips,Phase103.shared,
            Phase103.expanded,Cut128.cuts,Cut128.miss,Cut128.hits}""")])


def build(folder,a,code):
    target=base.base.prev
    orbit=target.orbit
    chunk=ref.generated(folder,base.JAVA[0],[("var value=ChunkSerializer.write(level,chunk);",
                                              "var value=research.line.Cut128.encode(level,chunk);")])
    palette=folder/"Palette124.java"
    original=leaves.JAVA[1].read_text(encoding="utf8")
    palette.write_text(original[:original.index("    private static CompoundTag slot(")]+"}\n",
                       encoding="utf8",newline="\n")
    save=ref.generated(folder,leaves.JAVA[0],[("Trace123.inside()","Cut128.inside()")])
    def generate(tmp):
        generated=interval.generate(tmp,False)
        # No phase skew in this fixture. Reuse the 122 spatial projection: all layers share 16 chunks.
        wide=ref.generated(tmp,interval.PHASE,[
            ("static final int WIDTH=512;","static final int WIDTH=61440;"),
            ("z<16;z+=8","z<32;z+=8"),
            ("bulk++;","bulk=(int)(t-origin[g]);")])
        return [wide if p==interval.PHASE else p for p in generated]
    engine=SimpleNamespace(d=orbit.d,HOOKS=[*orbit.HOOKS,"Work125","View125","Save124"],generated=generate)
    with patch.object(target,"orbit",engine),patch.object(base,"JAVA",[chunk,base.JAVA[1],palette,save,HOOK]):
        return prior.build(folder,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    base.collect(parser.parse_args().output,JOBS,sources(),bench,build)
