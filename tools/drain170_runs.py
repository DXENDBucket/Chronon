"""Keep the two remaining delivery events in the ordered stream after the source is empty."""
import argparse
from pathlib import Path
from unittest.mock import patch

import supply165_runs as supply
from supply165_runs import batch,check,lab,hashes,ref

EXP=lab.ROOT/"experiments/170"
PATCH=EXP/"Drain.java.inc"
JOBS={"0A170C":(1024,2,5)}
CHUNKS=16


def sources():
    return supply.sources()|hashes(Path(__file__),PATCH)


def enable(code,tail):
    return ref.replace(code,[
        ("static final char ARM165",f"static final boolean TAIL170={str(tail).lower()};\n    static final char ARM165"),
        ("input_ns,check_ns,dispatch_ns,input_B","input_ns,check_ns,dispatch_ns,input_B,tail170,pipe_exit,press_exit"),
        ("Stream152.dispatchNs,Stream152.inputBytes", "Stream152.dispatchNs,Stream152.inputBytes,TAIL170?1:0,Stream152.pipeExit,Stream152.pressExit") ])


def adapt(tmp,a,code,base):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"tail"
        dst.mkdir()
        changes={
            "Phase103.java":[
                ("&& !in[first].getItem(0).isEmpty()", "&& (!in[first].getItem(0).isEmpty() || Stream152.canDrain())"),
                ("        return work<0 ? raw : 8-work;","""        if (work==0 && Stream152.noCooldown()) return 0;
        return work<0 ? raw : 8-work;"""),
                ("            serving=false;\n            valid[0]=false;\n            live--;",
                 """            serving=false;
            valid[0]=false;
            live--;
            if (Stream152.complete()) return;""")],
            "Stream152.java":[
                ("    private static int stock;", "    private static int stock;\n"+PATCH.read_text(encoding="utf8")),
                ("offers=marks=created=cleared=probes=logical=0;","pipeExit=pressExit=offers=marks=created=cleared=probes=logical=0;"),
                ("        if (loading) return i<front?64:0;","        if (loading) return i<front?64:0;\n        if (stock==0) return 0;"),
                ("&& stock==0 && live==N", "&& stock==0 && live==N && emptied==0"),
                ("        if (stock==0) {\n            check(!owned,", """        boolean closing=canDrain();
        if (stock==0 && !closing) {
            check(!owned,"""),
                ("        running=true;", "        long now=level.getGameTime();\n        running=true;"),
                ("            Series149.moved++;", "            if (closing) settle(i,now);\n            Series149.moved++;"),
                ("        stock--;", """        if (closing) {
            if (++emptied==2) owned=false;
        } else stock--;""")]}
        check(sum(p.name in changes for p in java)==len(changes),"tail injection sites")
        files=[ref.generated(dst,p,changes[p.name]) if p.name in changes else p for p in java]
        return jar(folder,mod,files,hooks)
    with patch.object(ref,"jar",wrapper):
        return base(tmp,a,code)


def bench(c,arm):
    return enable(supply.bench(c,arm),True)


def build(tmp,a,code):
    return adapt(tmp,a,code,supply.build)


def checked(rows,c,chunks,capture=False):
    n,stacks,floor=c
    stop=stacks*512
    tail=rows[0]["tail170"]
    check(tail in (0,1) and len(rows)==stop+9,"strategy")
    for k,r in enumerate(rows):
        check(r["arm165"]==ord("C") and r["tail170"]==tail and
              r["pipe_exit"]==n*tail*(k==stop) and r["press_exit"]==n*tail*(k==stop+8),"exit")
    if not tail:
        yield from supply.checked(rows,c,chunks,capture)
        return
    # Up to the last source withdrawal the 165 model still applies, unmodified.
    import itertools
    yield from itertools.islice(supply.checked(rows,c,chunks,capture),stop)
    for k in range(stop,stop+9):
        r=rows[k]
        p=rows[k-1]
        delivery=k%8==0
        check((r["tick"],r["phase"],r["t"])==(k+60,"refill",k-121) and
              r["attempts"]==r["made"]==r["products"]==n*delivery and
              r["order"]==supply.old.order(n*delivery,chunks*2,floor),"terminal events")
        check(r["series"]==r["dense"]==r["levels"]==r["mode"]==1 and r["label"]==ord("C") and
              r["bulk"]==k%8 and r["projected"]==n*(not delivery) and r["moved"]==n*delivery and
              r["marks"]==chunks*delivery and r["views"]==6*delivery and r["checks"]==9*delivery and
              r["dirty"]==chunks and 0<=r["writes"]<=chunks and 0<=r["cleared"]<=n*int(k==stop)
              and r["synced"]>=n*int(k==stop),"terminal work")
        check(all(r[key]==0 for key in ("direct","avoided","restored","turns","hits","fast","store","skipped",
              "raw","pipe","reused","empty","added","drained","scans","supply_marks","offers","logical165",
              "created","probes165","input_ns","input_B","check_ns","calls","signals","failed")),"residual work")
        check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and
              r["wall_ns"]>=r["blocks_ns"]>0 and 0<=r["dispatch_ns"]<=r["blocks_ns"] and
              (r["dispatch_ns"]>0)==delivery and r["cpu1"]>=r["cpu0"] and
              min(r[key] for key in ("cpu0","heap_B","alloc_B","qin","qout","done","saves","encodes","encode_ns"))>=0
              and r["issued"]>=r["completed"] and all(r[key]>=p[key] for key in ("issued","completed")),"clock")
        if chunks>16:
            check(r["ticking"]==chunks and 0<=r["target_done"]<=r["target_issued"]<=r["issued"] and
                  all(r[key]>=p[key] for key in ("target_issued","target_done")),"coverage")
        yield dict(r,step=k,size=n,pending=n*int(k<stop+8))


def annotate(rows,c):
    return checked(rows,c,CHUNKS,True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        supply.old.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
