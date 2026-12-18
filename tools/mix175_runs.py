"""Cross over the actual 24 stack input policy inside each server, changing only at refill boundaries."""
import argparse
from pathlib import Path
from unittest.mock import patch

import sustain168_runs as d
from sustain168_runs import lab,batch,CHUNKS,route,change,hashes
from supply165_runs import check,ref

EXP=lab.ROOT/"experiments/175"
JOBS={f"0A175{arm}":(61440,24,5) for arm in "PC"}


def schedule(arm):
    check(arm in ("P","C"),"arm")
    return ("PCCPCPPC" if arm=="P" else "CPPCPCCP")*3


def sources():
    return d.sources()|hashes(Path(__file__))


def bench(c,arm):
    return ref.replace(d.bench(c,arm),[
        (f"static final char ARM165='{arm}';",f"""static char ARM165='{arm}';
    static final String PLAN175="{schedule(arm)}";"""),
        ("static final boolean SHARED165=ARM165=='H' || ARM165=='E' || ARM165=='C',TIMED165=ARM165!='O';",
         f"""static boolean SHARED165=ARM165=='C';
    static final boolean TIMED165=true;"""),
        ("Stream152.begin(); Stream152.reset165();","""Stream152.begin(); Stream152.reset165();
        ARM165=PLAN175.charAt(Math.min(step/512,23));
        SHARED165=ARM165=='C';""")])


def build(tmp,a,code):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"switch"
        dst.mkdir()
        stream,=[p for p in java if p.name=="Stream152.java"]
        src=ref.generated(dst,stream,[
            ("if (ARM165=='C' || ARM165=='E') stamp=new int[live];","stamp=new int[live];"),
            ("long base=TIMED165?bean.getCurrentThreadAllocatedBytes():0;","""long base=TIMED165?bean.getCurrentThreadAllocatedBytes():0;
        check(!running && stock==0 && !loading && live==N,"unsafe crossover");
        // Charge the entire return of a zero balance to physical slots to this refill.
        if (!SHARED165 && owned) release();
        // P has just drained the last raw item in every lane through the physical path.
        if (SHARED165 && !owned) owned=true;""")])
        return jar(folder,mod,[src if p==stream else p for p in java],hooks)
    with patch.object(ref,"jar",wrapper):
        return d.build(tmp,a,code)


def annotate(rows,c):
    n,depth,floor=c
    check(c==(61440,24,5) and len(rows)==12297,"fixture")
    plan=schedule(chr(rows[0]["arm165"]))
    for k,r in enumerate(rows):
        stack=min(k//512,23)
        arm=plan[stack]
        shared=arm=="C"
        end=512*depth
        refill=0<k<end and k%512==0
        cross=refill and not shared and plan[stack-1]=="C"
        last=k%512==504
        active=16<=k<end and k%8==0
        due=k>=16 and k%8==0
        scan=k==16 or (refill and not shared)
        check(r["arm165"]==ord(arm) and (r["tick"],r["phase"],r["t"])==(k+60,"refill",k-121)
              and r["attempts"]==r["made"]==n*due and r["order"]==change.old.order(n*due,32,floor)
              and r["added"]==64*n*refill,"schedule or events "+str(k))
        check(r["moved"]==n*active and r["marks"]==16*active and r["views"]==6*due and
              r["scans"]==scan and r["drained"]==n*(cross or (last and not shared)) and
              r["synced"]>=14*active+n*cross and r["logical165"]==n*last and
              r["offers"]==(1 if shared else n)*refill and r["supply_marks"]==16*(refill and shared)
              and not r["probes165"],"ownership "+str(k))
        check(0<=r["created"]<=n*shared and 0<=r["cleared"]<=n*(shared or cross),"cache")
        for key,enabled in (("input_ns",refill),("check_ns",scan),("dispatch_ns",active)):
            check(r[key]>0 if enabled else r[key]==0,key+" "+str(k))
        check(0<=r["input_B"]<=r["alloc_B"] and (refill or not r["input_B"]) and
              r["check_ns"]+r["dispatch_ns"]<=r["blocks_ns"]<=r["wall_ns"]-r["input_ns"],"nested clocks")
        check(r["levels"]==(3 if k<241 else 1) and r["blocks_ns"]>0 and
              r["cpu1"]>=r["cpu0"] and min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin",
                "qout","done","saves","encodes","encode_ns","completed"))>=0 and
              r["issued"]>=r["completed"] and r["failed"]==r["calls"]==r["signals"]==0 and
              r["mode"]==1 and r["label"]==ord("C"),"timing")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and all(r[key]>=p[key] for key in
                  ("issued","completed")),"order")
        bulk=k%8 if 8<k<end else 0
        push=8<=k<=end and k%8==0
        pull=k<end and k%8==0
        dispatch=0 if bulk or active else n
        wanted=dict(turns=2*dispatch,bulk=bulk,reused=3*dispatch*due,fast=dispatch*pull*push,
            hits=dispatch*(1+due),store=2*dispatch*due,skipped=dispatch*(int(k>=9)+3*push+due),
            pipe=dispatch*(pull+int(k%8==0 and k<=end)),raw=2*dispatch*pull+n*(not shared and refill),
            empty=n*int(k in (end,end+8)))
        check(all(r[key]==v for key,v in wanted.items()),"actual host work "+str(k))
        check(r["dirty"]==sum(wanted[key] for key in ("pipe","raw","skipped","store"))+
              CHUNKS*int(bool(bulk or active))+r["supply_marks"] and 0<=r["writes"]<=min(CHUNKS,r["dirty"]),"dirty")
        yield dict(r,step=k,size=n,pending=n*(64*min(depth,1+k//512)-max(0,k//8-1)))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        d.deep.small.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build,"final")
