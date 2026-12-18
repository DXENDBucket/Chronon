"""Hold one world hot. Cross the route every 160 or 320 ticks, complement it in a fresh JVM."""
import argparse
from pathlib import Path
from unittest.mock import patch
import deep159_runs as old
from deep159_runs import batch,small,wire,ref,lab,CHUNKS,annotate,build

EXP=lab.ROOT/"experiments/164"
JOBS={f"0A164{k}":(61440,24,5) for k in "CP"}


def sources():
    return old.sources()|wire.hashes(Path(__file__))


def route(j,k):
    block=min(75,max(0,(k-121)//160))
    return (block%4 in (0,3))==j.endswith("C")


def bench(c,arm):
    return ref.replace(old.bench(c,arm),[
        (f"static final boolean PACK157={str(arm=='C').lower()},METER157=true,SHADOW157=false;",
         f"""static boolean PACK157;
    static final boolean FIRST164={str(arm=='C').lower()},METER157=true,SHADOW157=false;"""),
        ("Packed157.reset();", """int block164=Math.min(75,Math.max(0,step-121)/160);
        PACK157=FIRST164 ^ (((block164^(block164>>1))&1)!=0);
        Packed157.reset();""")])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
