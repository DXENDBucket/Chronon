"""A real mutable stack need only retire its own lane if all other ports are still private."""
import argparse
from pathlib import Path
from unittest.mock import patch
import borrow141_runs as old
from borrow141_runs import lab,ref,check

EXP=lab.ROOT/"experiments/144"
JOBS={f"0A144{k}":(61440,2,5) for k in "PC"}


def sources():
    return old.sources()|{Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(config,arm):
    return ref.replace(old.bench(config,"C"),[("static final boolean PACKED=true",
        f"static final boolean LOCAL={str(arm=='C').lower()},PACKED=true")])


ISOLATE="""if (active() && s.lane>=0) {
            if (LOCAL) detach(s,s.lane); else release();
        }
    }
    private static void detach(Tracked56 s,int i) {
        thread();
        check(s.lane==i,"changed backing");
        s.lane=-1;
        check(s.mask()==0,"unexpected items");
        int left=total(i);
        for (int slot=0;left>0;slot++,left-=64)
            s.set(slot,new ItemStack(Items.STONE,Math.min(left,64)));
        retired++;
    }
    public static void release() {
        if (!active()) return;
        thread();
        for (int i=0;i<live;i++) {
            Tracked56 s=list(out[i]);
            if (s.lane>=0) detach(s,i);
        }
        owner=null;
    }"""


def build(tmp,a,code):
    jar=ref.jar
    def adapt(folder,mod,java,hooks):
        path=folder/"individual"
        path.mkdir()
        src=old.EXP/"Sink141.java"
        text=src.read_text(encoding="utf8")
        edits=[
            (text[text.index("if (active() && s.lane>=0) release();"):text.index("    public static boolean save")].rstrip(),ISOLATE),
            ("return rounds==27*64?-1:rounds>>>6;","return list(b).lane<0?-2:rounds==27*64?-1:rounds>>>6;"),
            ("if (!active()) return b.getItem(slot);","if (!active() || list(b).lane<0) return b.getItem(slot);"),
            ("if (!active()) return new ItemStack(item,count);",
             "if (!active() || list(out[front]).lane<0) return new ItemStack(item,count);"),
            ('check(out[front]==b && slot==rounds>>>6 && item==samples[1+(rounds&63)],"publication order");',
              """check(out[front]==b,"wrong station");
        if (list(b).lane<0) {
            Prefix118.put(b,slot,item);
            if (++front==live) { front=0; rounds++; }
            return;
        }
        check(slot==rounds>>>6 && item==samples[1+(rounds&63)],"publication order");"""),
            ("if (active()) {\n                    check(portion", "if (active() && list(out[index]).lane>=0) {\n                    check(portion")]
        borrow=old.EXP/"Borrow141.java"
        check(java.count(src)==java.count(borrow)==1,"inputs")
        swap={src:ref.generated(path,src,edits),borrow:ref.generated(path,borrow,[
                    ('!Sink141.active() && old.getCount()==2','Sink141.active()==LOCAL && old.getCount()==2')])}
        return jar(folder,mod,[swap.get(p,p) for p in java],hooks)
    with patch.object(ref,"jar",adapt):
        return old.build(tmp,a,code)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    old.collect(parser.parse_args().output,JOBS,sources,bench,build)
