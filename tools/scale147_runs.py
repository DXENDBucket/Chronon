"""Test physical vs prefix publication at the highest 32-chunk load, with both host paths instrumented."""
import argparse
from pathlib import Path
from unittest.mock import patch

import wide143_runs as wide
import group142_runs as small
from wide143_runs import lab,batch,CHUNKS,ref

EXP=lab.ROOT/"experiments/147"
JOBS={f"{i}A147{k}":(155648,2,-58) for i,order in enumerate(("CP","PC","CP")) for k in order}
cargo=wide.old.cargo


def sources():
    return wide.sources()|small.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(config,arm):
    code=wide.bench(config,"C")
    # Compose the existing source generators; retain both sets of counters.
    code=ref.replace(code,[
        ("avoided,cycled,ticking,target_issued,target_done\\n","ticking,target_issued,target_done,avoided,cycled\\n"),
        ("Phase103.repeats,cycled,Wide143.visited,Wide143.issued,Wide143.completed.get()}",
         "Wide143.visited,Wide143.issued,Wide143.completed.get(),Phase103.repeats,cycled}")])
    with patch.object(cargo,"bench",lambda c,k:code):
        return small.bench(config,arm)


def build(tmp,a,code):
    original=cargo.build
    def compact(folder,mod,src):
        with patch.object(cargo,"build",original):
            return small.build(folder,mod,src)
    with patch.object(cargo,"build",compact):
        return wide.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(batch,plan=wide.plan,annotate=wide.annotate):
        cargo.collect(parser.parse_args().output,JOBS,sources,bench,build)
