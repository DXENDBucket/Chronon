"""Compare native Stone Line execution with a sealed transition that still posts every event."""
import argparse
from pathlib import Path
from unittest.mock import patch
import scale147_runs as high
import borrow141_runs as small
from scale147_runs import ref,lab,batch
from borrow141_runs import check

EXP=lab.ROOT/"experiments/149"
SERIES=EXP/"Series149.java"
JOBS={f"0A149{k}":(1024,2,5) for k in "PC"}
NORMAL=batch.annotate


def sources():
    return high.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),SERIES)}


def variant(code,arm,depth,capture=False):
    return ref.replace(code,[
        ("static final boolean RECYCLE=true;",f"""static final boolean RECYCLE=true;
    static final int DEPTH149={depth};
    static final boolean SERIES={str(arm=="C").lower()},CAPTURE149={str(capture).lower()};"""),
        ("Sink141.admit(PACKED);","Sink141.admit(PACKED); Series149.init(32);"),
        ("Sink141.begin();","Sink141.begin(); Series149.begin();"),
        ("if (BORROW) Borrow141.before();","Series149.inspect(attempts,false);"),
        ("if (BORROW) Borrow141.after();","Series149.inspect(made-1,true);"),
        ("if (BORROW) Borrow141.finish();",'''if (CAPTURE149) net.minecraft.nbt.NbtIo.writeCompressed(
                    Series149.cuts,Path.of("boundary.dat"));'''),
        ("retired,checks\\n","retired,checks,series,moved,marks,views\\n"),
        ("Sink141.retired,Sink141.checks}","Sink141.retired,Sink141.checks,SERIES?1:0,Series149.moved,Series149.marks,Series149.views}") ])


def bench(c,arm):
    return variant(small.bench(c,"C",False),arm,32,True)


def adapt(tmp,a,code,build):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"series"
        dst.mkdir()
        rules={
            "Term95.java":[("            var m=machines[i];\n            var h=hoppers[i];\n            if (Phase103.serving)",
               """            if (i==0 && Series149.run(level)) {
                Phase103.admit(n-1);
                break;
            }
            var m=machines[i];
            var h=hoppers[i];
            if (Phase103.serving)""")],
            "Phase103.java":[("Delta100.hits-start!=WIDTH || direct!=WIDTH",
                        "Delta100.hits-start+Series149.moved!=WIDTH || direct+Series149.moved!=WIDTH"),
                        ("blocked || Delta100.hits-start!=WIDTH","blocked || Delta100.hits-start+Series149.moved!=WIDTH")],
            "Sink141.java":[("    public static void expose(Tracked56 s) {",
                """    static void produce(int i) {
        check(front==i && rounds<27*64,"ordered sink");
        if (++front==live) { front=0; rounds++; }
        products++;
    }
    public static void expose(Tracked56 s) {""")]}
        check(sum(p.name in rules for p in java)==len(rules),"series sites")
        files=[ref.generated(dst,p,rules[p.name]) if p.name in rules else p for p in java]
        return jar(folder,mod,[*files,SERIES],hooks)
    with patch.object(ref,"jar",wrapper):
        return build(tmp,a,code)


def build(tmp,a,code):
    return adapt(tmp,a,code,small.build)


def eligible(k,end):
    return 16<=k<end and k%8==0 and k%512!=504


def validate(r,k,c,chunks):
    n,stacks,_=c
    use=r["series"]
    check(use in (0,1),"mode")
    fast=use and eligible(k,512*stacks)
    check(r["moved"]==n*fast and r["marks"]==chunks*fast,"series coverage")
    check(r["views"]==6*int(k>=16 and k%8==0),"read coverage")
    if fast:
        check(all(r[field]==0 for field in ("turns","reused","fast","skipped","hits","store","pipe",
              "direct","avoided","cycled","restored","empty","bulk","projected","prefix","slots")),"native path")
        check(r["raw"]==r["added"]//64 and r["dirty"]==r["raw"]+r["marks"] and
              0<=r["writes"]<=chunks,"first dirty touch")


def annotate(rows,c,base=NORMAL,chunks=16):
    # Legacy checks use their original operation counts only on native ticks.
    n,stacks,_=c
    end=512*stacks
    check(len(rows)==end+9,"ticks")
    order=high.wide.order if chunks>16 else batch.base.prev.ordinary.s.order
    for k,r in enumerate(rows):
        validate(r,k,c,chunks)
        if r["moved"]:
            check((r["tick"],r["t"],r["phase"])==(k+60,k-121,"refill") and
                  r["order"]==order(n) and r["attempts"]==r["made"]==n,"event delivery")
            check(r["added"]==64*n*int(k%512==0) and r["levels"]==(3 if k<241 else 1)
                  and r["wall_ns"]>=r["blocks_ns"]>0 and r["cpu1"]>=r["cpu0"] and
                  min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin","qout","done",
                     "saves","encodes","encode_ns","completed"))>=0 and r["issued"]>=r["completed"]
                  and r["failed"]==r["calls"]==r["signals"]==0 and r["mode"]==1 and r["label"]==ord("C"),"counters")
            if chunks>16:
                check(r["ticking"]==chunks and 0<=r["target_done"]<=r["target_issued"]<=r["issued"],"chunks")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and all(r[key]>=p[key] for key in
                  (("issued","completed","target_issued","target_done") if chunks>16 else ("issued","completed"))),"order")
    # Reuse the original validator for every non-series tick. A temporary copy with its expected
    # reference counts allows it to advance past the series ticks. Never report these placeholders.
    native=[]
    for r in rows:
        if not r["moved"]:
            native.append(r)
        else:
            native.append(dict(r,turns=2*n,reused=3*n,fast=n,hits=2*n,store=2*n,skipped=5*n,
                pipe=2*n,raw=2*n+r["raw"],dirty=11*n+r["raw"]))
    for r,old in zip(rows,base(native,c),strict=True):
        yield dict(r,step=old["step"],size=n,pending=old["pending"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        small.collect(parser.parse_args().output,JOBS,sources,bench,build)
