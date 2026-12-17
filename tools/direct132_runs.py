"""Keep every NeoForge event. Fuse the due transition and use one room search in a read-only Before."""
import argparse
from pathlib import Path
from unittest.mock import patch

import joint128_runs as prior
from joint128_runs import lab,ref,interval,base,check

EXP=lab.ROOT/"experiments/132"
MIX=EXP/"Direct132.java"
CLOCK=EXP.parent/"100/Clock100.java"
JOBS={f"{i}A132{k}":(61440,1,5) for i,order in enumerate(("PC","CP","PC")) for k in order}


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),MIX,CLOCK)}


def bench(config,arm):
    return ref.replace(prior.bench(config),[
        ("static final int N=",f"static final char POLICY='{arm}';\n    static final int N="),
        ("Prefix118.enabled=true;","""Prefix118.enabled=true;
        Phase103.enabled=POLICY!='P';
        Phase103.reuse=POLICY=='C';"""),
        ("attempts++;","""if (attempts==0 || attempts==live/2 || attempts==live-1) {
            check(event.machine==machines[attempts] && event.machine.progress()==8,"before");
            check(hoppers[attempts].getLastUpdateTime()==event.machine.getLevel().getGameTime()-1,"hopper");
            if (attempts+1<live) check(machines[attempts+1].progress()==7,"future");
            if (attempts>0) check(machines[attempts-1].progress()==0,"past");
        }
        attempts++;"""),
        ('"finish order");','''"finish order");
        if (made==1 || made==live) check(event.machine.progress()==0,"after");'''),
        ("Phase103.shared=Phase103.expanded=0;","""Phase103.shared=Phase103.expanded=0;
        Phase103.direct=Phase103.repeats=0;"""),
        ("learned,repeated\\n","learned,repeated,direct,avoided\\n"),
        ("Cut128.miss,Cut128.hits}","Cut128.miss,Cut128.hits,Phase103.direct,Phase103.repeats}") ])


PHASE=[
    ("static int bulk,start,expanded,shared,next;","""static int bulk,start,expanded,shared,next;
    public static boolean enabled,serving,reuse;
    public static int direct,slot,repeats;
    public static net.minecraft.world.level.block.entity.BarrelBlockEntity checked;"""),
    ("return (int)(through[i/WIDTH]-origin[i/WIDTH]);","""if (serving && (i<next || (i==next && be==machines[i]))) return -1;
        return (int)(through[i/WIDTH]-origin[i/WIDTH]);"""),
    ("public static void release() {","""public static void release() {
        if (serving) throw new AssertionError("unexpected escape in closed delivery");"""),
    ("static void admit(int last) {","""static void admit(int last) {
        if (serving) {
            if (checked!=null || live!=1 || Delta100.hits-start!=WIDTH || direct!=WIDTH)
                throw new AssertionError("incomplete direct transition");
            serving=false;
            valid[0]=false;
            live--;
        }"""),
    ("if (t!=through[g]+1 || t-origin[g]>=8) {","""if (enabled && t==through[g]+1 && t-origin[g]==8 && !in[first].getItem(0).isEmpty()) {
            // One group of identically fed lines. Depletion uses the original final-cycle fallback.
            if (g!=0 || valid.length!=1 || blocked) throw new AssertionError("eligibility");
            serving=true;
            next=0;
            return false;
        }
        if (t!=through[g]+1 || t-origin[g]>=8) {""")]


def build(tmp,a,code):
    original=interval.generate
    gen=ref.generated
    orbit=base.base.prev.orbit
    width=int(code.split("static final int N=")[1].split(";")[0])
    check(width%1024==0 and width>=1024,"width")
    def files(folder,observe):
        items=original(folder,observe)
        term=items[0]
        src=ref.replace(term.read_text(encoding="utf8"),[
            ("var m=machines[i];\n            var h=hoppers[i];\n            if (m.isRemoved())",
             """var m=machines[i];
            var h=hoppers[i];
            if (Phase103.serving) Phase103.next=i;
            if (m.isRemoved())"""),
            ("if (!Delta100.move(level,i,h,m)) HopperBlockEntity.pushItemsTick(level,h.getBlockPos(),h.getBlockState(),h);",
             """if (!Delta100.move(level,i,h,m)) {
                if (Phase103.serving) throw new AssertionError("transfer rejected");
                HopperBlockEntity.pushItemsTick(level,h.getBlockPos(),h.getBlockState(),h);
            }""")])
        term.write_text(src,encoding="utf8",newline="\n")
        clock=gen(folder,CLOCK,[("return cooldownTime==1;",
              "return research.line.Phase103.serving || cooldownTime==1;")])
        check(items.count(CLOCK)==1,"clock site")
        return [*(clock if p==CLOCK else p for p in items),MIX]
    def create(folder,path,pairs):
        if path==interval.PHASE:
            pairs=[(a,b.replace("WIDTH=61440;",f"WIDTH={width};")) for a,b in pairs]+PHASE
        return gen(folder,path,pairs)
    with patch.object(interval,"generate",files),patch.object(ref,"generated",create),\
         patch.object(orbit,"HOOKS",[*orbit.HOOKS,"Direct132"]):
        return prior.build(tmp,a,code)


def collect(out,jobs=JOBS,source=sources):
    order=iter(jobs)
    base.collect(out,jobs,source(),lambda c:bench(c,next(order)[-1]),build)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    collect(parser.parse_args().output)
