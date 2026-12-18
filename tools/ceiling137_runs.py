"""Climb to the physical height limit of a 16-chunk fixture, then descend with the opposite policy."""
import argparse
from pathlib import Path
from unittest.mock import patch

import cargo133_runs as cargo
from cargo133_runs import lab,ref,direct,check

EXP=lab.ROOT/"experiments/137"
SIZES=(16384,61440,77824)
JOBS={f"{i}A137{k}":(SIZES[i],2,-58) for i,k in
      ((0,"P"),(1,"C"),(2,"P"),(2,"C"),(1,"P"),(0,"C"))}


def sources():
    return cargo.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(config,arm):
    code=cargo.bench(config,arm)
    if arm=="P":
        code=ref.replace(code,[("static final char POLICY='C';","static final char POLICY='P';")])
    return code


def build(tmp,a,code):
    # The highest source barrel is at 319. There is no legal neighbour or receiving block at 320.
    jar=ref.jar

    def ceiling(folder,mod,java,hooks):
        files=[p for p in java if p.name=="Flow83.java"]
        check(len(files)==1,"flow binding")
        adjusted=folder/"ceiling"
        adjusted.mkdir()
        replacement=ref.generated(adjusted,files[0],[("!w.getBlockState(b.above()).is(Blocks.AIR)",
            """(!w.getBlockState(b.above()).is(Blocks.AIR) &&
                        !(b.above().getY()==320 && w.isOutsideBuildHeight(b.above())
                            && w.getBlockState(b.above()).is(Blocks.VOID_AIR)))""")])
        return jar(folder,mod,[replacement if p==files[0] else p for p in java],hooks)

    with patch.object(ref,"jar",ceiling),patch.object(direct,"PHASE",[*direct.PHASE,
            ("(p.getY()-5)/5","(p.getY()+58)/5")]):
        return cargo.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
