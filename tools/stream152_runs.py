"""Check a complete prefix transition with no stationary per-line writes inside the subscriber loop."""
import argparse
from pathlib import Path
from unittest.mock import patch

import series149_runs as prior
from series149_runs import lab,ref,batch,check

EXP=lab.ROOT/"experiments/152"
STREAM=EXP/"Stream152.java"
VIEW=EXP/"Press.java.inc"
JOBS={"0A152C":(1024,2,5)}
annotate=prior.annotate


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),STREAM,VIEW)}


def variant(code,enabled):
    return ref.replace(code,[
        ("static final boolean RECYCLE=true;",f"static final boolean DENSE={str(enabled).lower()},RECYCLE=true;"),
        ("Series149.init(32);","Series149.init(32); if (DENSE) Stream152.bind();"),
        ("Series149.begin();","Series149.begin(); Stream152.begin();"),
        ("moved,marks,views\\n","moved,marks,views,dense,scans,drained,synced\\n"),
        ("Series149.moved,Series149.marks,Series149.views}",
         "Series149.moved,Series149.marks,Series149.views,DENSE?1:0,Stream152.batches,Stream152.drained,Stream152.reads}") ])


def bench(c,arm):
    return variant(prior.bench(c,arm),True)


def adapt(tmp,a,code,build):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"stream"
        dst.mkdir()
        rules={
            "Series149.java":[("    private static final MethodHandle BEFORE","    static final MethodHandle BEFORE"),
                             ("    private static final MethodHandle FINISH","    static final MethodHandle FINISH"),
                             ("if (!SERIES ||","if (DENSE) return Stream152.run(level);\n        if (!SERIES ||")],
            "Phase103.java":[("        if (serving && (i<next", """        if (Stream152.running) {
            if (i<next) return 0;
            if (i==next && be==machines[i]) return Stream152.spent?0:8;
        }
        if (serving && (i<next"""),
                ("return work<0 ? raw : raw+work;","""if (DENSE && work>=0) return through[0]+(Stream152.running && work==0?1:0);
        return work<0 ? raw : raw+work;"""),
                ("if (work==0) return;","if (work==0 && !DENSE) return;")],
            "Sink141.java":[("if (active() && s.lane>=0) release();",
                             "if (active() && s.lane>=0) release(); else if (DENSE) Stream152.sync(s);"),
                            ("if (!active() || s.lane<0) return false;",
                             "if (DENSE) Stream152.sync(s);\n        if (!active() || s.lane<0) return false;"),
                            ("if (!active()) return;\n        thread();\n        for (int i=0;i<live;i++)",
                             "if (!active()) return;\n        thread();\n        Stream152.release();\n        for (int i=0;i<live;i++)")],
            "Views125.java":[("    @Shadow private int progress;","    @Shadow private int progress;\n"+VIEW.read_text(encoding="utf8"))]}
        check(sum(p.name in rules for p in java)==len(rules),"stream sites")
        files=[ref.generated(dst,p,rules[p.name]) if p.name in rules else p for p in java]
        return jar(folder,mod,[*files,STREAM],hooks)
    with patch.object(ref,"jar",wrapper):
        return build(tmp,a,code)


def build(tmp,a,code):
    return adapt(tmp,a,code,prior.build)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
