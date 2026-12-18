"""Two identical ordered drains. Only 112 versioned controlled saves may speculate on compression."""
import argparse
import json
from pathlib import Path
import re
from unittest.mock import patch

import checkpoint174_runs as old
from checkpoint174_runs import lab,ref,wide,hashes,check,osmeter

EXP=lab.ROOT/"experiments/179"
POOL=EXP/"Pool.java.inc"
PREP=EXP.parent/"23/Prep.java"
HOOK=EXP.parent/"22/Hooks.java"
ACCESS=HOOK.with_name("FileAccess.java")
COUNTS=(56,)
CAPACITY=12
KEYS="workers init offered used full oversized invalid merged rejected snapshot validate encode wait bytes packed high queue verify cpu alloc".split()


def sources(dst):
    trace=ref.generated(dst,old.TRACE,[
        ("    private static int request;", """    private static int request;
    private static final boolean[] tracked=new boolean[LIMIT];
    static boolean controlled(CompoundTag tag) {
        synchronized(tags) {
            Integer id=tags.get(tag);
            return id!=null && tracked[id];
        }
    }"""),
        ("version[id]=tag","tracked[id]=request!=0;\n            version[id]=tag")])
    access=ref.generated(dst,ACCESS,[("research.deadlines.mixin","research.guard")])
    hook=ref.generated(dst,HOOK,[("research.deadlines.mixin","research.guard"),("research.deadlines.Prep","research.line.Prep")])
    code=PREP.read_text(encoding="utf8").split("    static void init()")[0]
    original=PREP.read_text(encoding="utf8")
    code+=original[original.index("    static long usage(boolean cpu)") :original.index("    static void finish(")]
    code=code.replace("Save15.bean","Bench49.bean")
    code=ref.replace(code,[
        ("package research.deadlines;","package research.line;"),
        ("research.deadlines.mixin.FileAccess","research.guard.FileAccess"),
        ("LIMIT=48",f"LIMIT={CAPACITY}"),
        ("new Pool(2)","new Pool(4)"),
        ("new Buffer(256*1024)","new Buffer(3*1024*1024)"),
        ("final Buffer out=new Buffer(32*1024);","final Buffer out=new Buffer(128*1024);\n        final byte[] scratch=new byte[32*1024];"),
        ("ok=true;","ok=checkFrame(slot,size);"),
        ("!enabled || !testing && (pos.x<192 || pos.x>=224 || pos.z<200 || pos.z>=216)","!enabled"),
        ("!testing && !Save15.byTag.containsKey(tag)","!Trace174.controlled(tag)"),
        ("enabled,testing;","enabled;"),("Chronon23-deflate-","Chronon179-deflate-")])
    check("Save15" not in code and "testing" not in code,"legacy guard")
    prep=dst/PREP.name
    prep.write_text(code+POOL.read_text(encoding="utf8"),encoding="utf8",newline="\n")
    return trace,prep,hook,access


class Trial(old.Trial):
    def __init__(self,n):
        check(n==56,"fixture")
        super().__init__(n)
        self.JOBS={j.replace("174","179"):c for j,c in self.JOBS.items()}

    def sources(self):
        return super().sources()|hashes(PREP,HOOK,ACCESS,POOL,Path(__file__))

    def bench(self,c,arm):
        check(arm in ("P","C"),"arm")
        return ref.replace(super().bench(c,"C"),[
            ("        Trace174.checkpoint(server.overworld());",
             "        if (step==1023) Prep.open("+str(arm=="C").lower()+");\n        Trace174.checkpoint(server.overworld());"),
            ("            wait171=System.nanoTime()-begin171;","            Prep.drain();\n            wait171=System.nanoTime()-begin171;"),
            ("Writes107.finish();","Writes107.finish(); Prep.emit();")])

    def build(self,tmp,a,code):
        jar=ref.jar
        def wrapper(folder,mod,java,hooks):
            dst=folder/"parallel"
            dst.mkdir()
            trace,*extra=sources(dst)
            check(java.count(old.TRACE)==1,"trace injection")
            return jar(folder,mod,[*[trace if p==old.TRACE else p for p in java],*extra],
                       [*hooks,"Offer22","Use22","FileAccess"])
        with patch.object(ref,"jar",wrapper):
            return super().build(tmp,a,code)

    def run(self,folder):
        super().run(folder)
        marker=folder/"runs/manifest.json"
        meta=json.loads(marker.read_text())
        for j in self.JOBS:
            text=(lab.WORK/f"guard49-{j}.log").read_text(encoding="utf8",errors="replace")
            lines=re.findall(r"PREP179 ([\d,]+)\r?$",text,re.M)
            check(len(lines)==1,"pool report")
            meta["extra"][j]["pool"]=dict(zip(KEYS,map(int,lines[0].split(",")),strict=True))
        marker.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    Trial(56).run(parser.parse_args().output/"56")
