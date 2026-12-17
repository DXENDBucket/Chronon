"""Recycle the previous closed input only after Finished, moving a whole hopper stack without split copies."""
import argparse
from pathlib import Path
from unittest.mock import patch

import direct132_runs as direct
from direct132_runs import lab,ref,interval,check

EXP=lab.ROOT/"experiments/133"
JOBS={f"{i}A133{k}":(61440,1,5) for i,order in enumerate(("CP","PC","CP")) for k in order}


def sources():
    return direct.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(config,arm):
    # Both paths have the identical due transition and the same observer. Even the last
    # one-item source uses the ordinary split path to keep empty-slot normalization.
    return ref.replace(direct.bench(config,"C"),[
        ("static final char POLICY=",f"static final boolean RECYCLE={str(arm=='C').lower()};\n    static int cycled;\n    static final char POLICY="),
        ("Phase103.direct=Phase103.repeats=0;","Phase103.direct=Phase103.repeats=cycled=0;"),
        ("direct,avoided\\n","direct,avoided,cycled\\n"),
        ("Phase103.direct,Phase103.repeats}","Phase103.direct,Phase103.repeats,cycled}") ])


REUSE="""if (RECYCLE && Phase103.serving && source.getCount()>1) {
            // The former one-item input was just consumed. Never resurrect the shared empty sentinel.
            Phase103.internal=true;
            net.minecraft.world.item.ItemStack spare;
            try {
                spare=m.getItem(0);
                if (spare==net.minecraft.world.item.ItemStack.EMPTY || !spare.isEmpty() ||
                        spare==source || spare==cargo || source==cargo)
                    throw new AssertionError("unowned stack");
                var item=h.removeItemNoUpdate(0);
                if (item!=cargo) throw new AssertionError("unexpected hopper alias");
                m.setItem(0,item);
                if (m.getItem(0)!=cargo || !h.getItem(0).isEmpty())
                    throw new AssertionError("detach before reuse");
            } finally { Phase103.internal=false; }
            m.setChanged();
            m.setChanged();
            source.shrink(1);
            b.setChanged();
            b.setChanged();
            spare.setCount(1);
            if (!spare.is(Items.COBBLESTONE) || !spare.getComponentsPatch().isEmpty() ||
                    spare.getCount()!=1) throw new AssertionError("payload");
            h.setItem(0,spare);
            h.setChanged();
            clock.chronon$step(time,8);
            if (!Flow83.commit(h)) throw new AssertionError("lost hopper");
            hits++;
            cycled++;
            return true;
        }"""


def build(tmp,a,code):
    generate=interval.generate
    def files(folder,observe):
        items=generate(folder,observe)
        path=items[1]
        check(path.name=="Delta100.java","transfer site")
        text=ref.replace(path.read_text(encoding="utf8"),[
            ("clock.chronon$step(time,0);","clock.chronon$step(time,0);\n        "+REUSE)])
        path.write_text(text,encoding="utf8",newline="\n")
        return items
    with patch.object(interval,"generate",files):
        return direct.build(tmp,a,code)


def collect(out,jobs=JOBS,source=sources,gen=bench,compiler=build):
    order=iter(jobs)
    direct.base.collect(out,jobs,source(),lambda c:gen(c,next(order)[-1]),compiler)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    collect(parser.parse_args().output)
