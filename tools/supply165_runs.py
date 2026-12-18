"""Change only the source inventory at a proven closed synchronous boundary."""
import argparse
from pathlib import Path
from unittest.mock import patch

import last153_runs as old
from last153_runs import lab,batch,check,ref
from packed157_runs import hashes

EXP=lab.ROOT/"experiments/165"
FILE=EXP/"Refill.java.inc"
CHUNKS=16
JOBS={f"0A165{a}":(1024,2,5) for a in "CEH"}
COLUMNS="arm165,offers,supply_marks,created,cleared,probes165,logical165,input_ns,check_ns,dispatch_ns,input_B"


def sources():
    return old.sources()|hashes(Path(__file__),FILE)


def enable(code,arm):
    check(arm in "OPHEC","arm")
    fields=",".join("Stream152."+key for key in
        ("offers","marks","created","cleared","probes","logical","inputNs","scanNs","dispatchNs","inputBytes"))
    original='''            for (int i=0;i<N;i++) if (selected(i)) {
                check(in[i].isEmpty(),"input occupied");
                in[i].setItem(0,new ItemStack(Items.COBBLESTONE,64));
                added+=64;
            }'''
    return ref.replace(code,[
        ("public final class Bench49 {",f"""public final class Bench49 {{
    static final char ARM165='{arm}';
    static final boolean SHARED165=ARM165=='H' || ARM165=='E' || ARM165=='C',TIMED165=ARM165!='O';"""),
        ("Stream152.begin();","Stream152.begin(); Stream152.reset165();"),
        (original,"            Stream152.refill();"),
        ("scans,drained,synced","scans,drained,synced,"+COLUMNS),
        ("Stream152.batches,Stream152.drained,Stream152.reads",
         "Stream152.batches,Stream152.drained,Stream152.reads,ARM165,"+fields)])


def adapt(tmp,a,code,base):
    jar=ref.jar
    def wrapper(folder,mod,java,hooks):
        dst=folder/"cohort"
        dst.mkdir()
        stream,=[p for p in java if p.name=="Stream152.java"]
        src=ref.generated(dst,stream,[
            ("    static void bind() {",FILE.read_text(encoding="utf8")+"""
    static void bind() {
        if (ARM165=='C' || ARM165=='E') stamp=new int[live];"""),
            ("if (stock==0 || s.lane>=-1) return;","if ((!owned && stock==0) || s.lane>=-1) return;"),
            ("        var item=s.get(0);","        if (owned) { load(s,i); return; }\n        var item=s.get(0);"),
            ("        if (stock==0) return;","        if (stock==0 && !owned) return;"),
            ("        stock=0;","        owned=false;\n        stock=0;"),
            ("        if (stock==0) {","""        if (stock==0) {
            check(!owned,"delivery without supply");
            long scan=TIMED165?System.nanoTime():0;"""),
            ("            stock=units;","""            stock=units;
            owned=SHARED165;
            if (TIMED165) scanNs=System.nanoTime()-scan;"""),
            ("        running=true;","        long dispatch=TIMED165?System.nanoTime():0;\n        running=true;"),
            ("if (stock==1) {","if (!SHARED165 && stock==1) {"),
            ("        stock--;","""        if (stock==1) logical=Series149.moved;
        stock--;
        if (TIMED165) dispatchNs=System.nanoTime()-dispatch;""")])
        return jar(folder,mod,[src if p==stream else p for p in java],hooks)
    with patch.object(ref,"jar",wrapper):
        return base(tmp,a,code)


def bench(c,arm):
    return enable(old.bench(c,"C"),arm)


def build(tmp,a,code):
    return adapt(tmp,a,code,old.build)


def checked(rows,c,chunks,capture=False):
    n,stacks,floor=c
    depth=chunks*2
    end=512*stacks
    check(len(rows)==end+9 and n%(32*depth)==0,"fixture")
    arm=chr(rows[0]["arm165"])
    check(arm in "OPHEC","unknown arm")
    shared=arm in "HEC"
    host=arm in "OPH"
    for k,r in enumerate(rows):
        due=k>=16 and k%8==0
        push=8<=k<=end and k%8==0
        pull=k<end and k%8==0
        active=16<=k<end and k%8==0
        bulk=k%8 if 8<k<end else 0
        refill=0<k<end and k%512==0
        scan=k==16 or (refill and not shared)
        last=k%512==504
        check((r["tick"],r["phase"],r["t"])==(k+60,"refill",k-121) and
              r["attempts"]==r["made"]==n*due and r["order"]==old.order(n*due,depth,floor)
              and r["added"]==64*n*refill,"events and supply "+str(k))
        check(r["series"]==r["dense"]==1 and r["moved"]==n*active and r["marks"]==chunks*active and
              r["views"]==6*due and r["scans"]==scan and r["drained"]==n*(last and not shared) and
              r["synced"]>=14*active,"cohort "+str(k))
        check(r["arm165"]==ord(arm) and r["logical165"]==n*last and
              r["offers"]==(1 if arm=="C" else n)*refill and r["supply_marks"]==chunks*(refill and not host)
              and r["probes165"]==3*capture*refill*(1+(arm!="C")),"refill "+str(k))
        check(0<=r["created"]<=n and 0<=r["cleared"]<=n and
              (not host or not r["created"]) and (shared or not r["cleared"]),"cache")
        for key,enabled in (("input_ns",refill),("check_ns",scan),("dispatch_ns",active)):
            check(r[key]>0 if enabled and arm!="O" else r[key]==0,key+" "+str(k))
        check(0<=r["input_B"]<=r["alloc_B"] and (refill and arm!="O" or not r["input_B"]) and
              r["check_ns"]+r["dispatch_ns"]<=r["blocks_ns"]<=r["wall_ns"]-r["input_ns"],"nested clocks")
        check(r["levels"]==(3 if k<241 else 1) and r["blocks_ns"]>0 and
              r["cpu1"]>=r["cpu0"] and min(r[key] for key in ("cpu0","begin_ns","heap_B","alloc_B","qin",
                "qout","done","saves","encodes","encode_ns","completed"))>=0 and
              r["issued"]>=r["completed"] and r["failed"]==r["calls"]==r["signals"]==0 and
              r["mode"]==1 and r["label"]==ord("C"),"timing")
        if chunks>16:
            check(r["ticking"]==chunks and 0<=r["target_done"]<=r["target_issued"]<=r["issued"],"chunks")
        if k:
            p=rows[k-1]
            check(r["begin_ns"]>=p["begin_ns"]+p["wall_ns"] and all(r[key]>=p[key] for key in
                  (("issued","completed","target_issued","target_done") if chunks>16 else ("issued","completed"))),"order")
        dispatch=0 if bulk or active else n
        wanted=dict(turns=2*dispatch,bulk=bulk,reused=3*dispatch*due,fast=dispatch*pull*push,
            hits=dispatch*(1+due),store=2*dispatch*due,skipped=dispatch*(int(k>=9)+3*push+due),
            pipe=dispatch*(pull+int(k%8==0 and k<=end)),raw=2*dispatch*pull+n*(host and refill),
            empty=n*int(k in (end,end+8)))
        check(all(r[key]==v for key,v in wanted.items()),"actual host work "+str(k))
        check(r["dirty"]==sum(wanted[key] for key in ("pipe","raw","skipped","store"))+
              chunks*int(bool(bulk or active))+r["supply_marks"] and 0<=r["writes"]<=min(chunks,r["dirty"]),"dirty")
        yield dict(r,step=k,size=n,pending=n*(64*min(stacks,1+k//512)-max(0,k//8-1)))


def annotate(rows,c):
    return checked(rows,c,CHUNKS,True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.object(batch,"annotate",annotate):
        old.prior.small.collect(parser.parse_args().output,JOBS,sources,bench,build)
