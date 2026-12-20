"""All accepted units have a corresponding debit. All failed attempts are observed and leave it intact."""
from qa_pointer import sources_match
import gzip
import re
import struct

import stock180_runs as d
from cross61_report import old,cli,write,check
from line48_report import nbt,integer,inventory
from outlet177_report import array_hash,HEADER,runtime,stock


def ledger(path,j):
    w=nbt.compound(gzip.decompress((path/(j+".dat")).read_bytes()))[b"data"][1][b"contents"][1][b"workshop"][1]
    retired=integer(w,b"retired",4)
    def data(k):
        kind,raw=w[k]
        check(kind==11 and len(raw)%4==0,"array")
        return struct.unpack(f">{len(raw)//4}i",raw)
    h,cold,mask=map(data,(b"head",b"other",b"mask"))
    check(not mask and len(h)==11 and h[0]==0x43483301 and h[-2:]==(array_hash(cold),1),"image")
    n,stacks,t,selected,delay,sent,total,debits=h[1:9]
    check(delay==0 and stacks==1 and 0<t<=521 and stock(t,stacks)[4]*n==total,"production")
    if j!="reopen":
        check((n,t,selected,cold,retired)==(2,521,1,(0,0,1),0) and
              debits==1+sent==(2 if j=="active" else 3),"completed")
    else:
        check((n,selected,sent,debits,cold,retired)==(1,0,0,0,(),125) and total>=1,"retired")
    return dict(job=j,age=t,made=total,debits=debits,retired=retired)


def physical(path,j,debits):
    chunk=nbt.compound(nbt.decode((path/(j+".bin")).read_bytes()))
    entries=chunk[b"block_entities"][1][1]
    by={tuple(integer(e,k) for k in (b"x",b"y",b"z")):e for e in entries}
    check(len(entries)==len(by),"duplicate block entity")
    check(integer(by[9,-60,7],b"OutputSignal")==15,"full signal")
    total=0
    for x,slots in ((11,{26}),(8,{0} if j=="active" else {0,1})):
        tag=by[x,-60,7]
        want={i:("minecraft:"+("stone" if i in slots else "dirt"),64) for i in range(27)}
        check(tag[b"id"]==(8,b"minecraft:barrel") and inventory(tag)==want,"occupied slots")
        total+=sum(qty for item,qty in inventory(tag).values() if item=="minecraft:stone")
    grants=2 if j=="active" else 3
    check(total==grants*63+(debits if j!="reopen" else 3),"stone conservation")
    return total


def audit(lines,j):
    check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    if j!="reopen":
        check("LIVE reply Unclaimed stock retained. Console only: chronon retire <lines> <stacks>" in lines,"overwrite")
    if j=="active":
        check("[Server] VERIFIED_REMOVED" in lines and "LIVE reply Active batch retained" in lines,"early replacement")
    else:
        mode="scan" if j=="resume" else "pulse"
        initial=2 if j=="resume" else 3
        check(f"mode={mode} lines=2 stacks=1 time=521 selected=1 changed=2 made=128 sent={initial}" in lines[5],"restart")
    before=dict(active=0,resume=2,reopen=3)[j]
    events=[]
    last=-1
    expected=None
    for line in lines:
        if j=="reopen" and before==3 and "LIVE reply " in line and "lines=1 stacks=1 time=0" in line:
            check("retired=125 " in line and before==3,"retire")
            before=0
        if line.startswith("LIVE event="):
            t,i,kind,a,b=line.split("=")[1].split(",")
            if i=="1":
                check((kind,a,b)==("cancel","0","0") and int(t)>last and expected is None,"B veto")
                last=int(t)
                continue
            check(i=="2" and expected is None and int(t)==last and int(a)==before and
                  kind in ("finish","cancel") and int(b)==before+(kind=="finish"),"observer")
            before=int(b)
            expected=(last,before,kind=="finish")
        if line.startswith("LIVE port="):
            tick,idx,result,made,count,left=map(int,re.findall(r"-?\d+",line))
            check(result in (-3,-2,-1,1) and expected==(tick,count,result==1) and tick%8==0 and left>=0,"attempt")
            expected=None
            events.append(dict(job=j,tick=tick,line=idx,result=result,made=made,sent=count,left=left))
    check(expected is None and events,"last event")
    done=[e["line"] for e in events if e["result"]==1]
    denied={(e["line"],e["result"],e["sent"]) for e in events if e["result"]<0}
    want=dict(active={(0,-3,0),(0,-3,1),(1,-2,1),(1,-3,2)},resume={(1,-3,2),(1,-3,3)},
              reopen={(1,-1,3),(0,-1,0)})[j]
    check(done==dict(active=[0,1],resume=[1],reopen=[])[j] and want<=denied,"missing boundary")
    return events


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+k for j in d.JOBS for k in (".bin",".dat",".txt")])
    runtime(meta)
    check(sources_match(meta["sources"],d.sources()),"inputs")
    attempts=[]
    summary=[]
    for j in d.JOBS:
        rows=audit((path/(j+".txt")).read_text().splitlines(),j)
        cut=ledger(path,j)
        check(cut["debits"]==rows[-1]["sent"],"disk balance")
        attempts.extend(rows)
        summary.append(dict(**cut,stone=physical(path,j,cut["debits"]),accepted=sum(t["result"]==1 for t in rows),
                     **{name:sum(t["result"]==code for t in rows) for name,code in (("veto",-1),("missing",-2),("full",-3))}))
    write(dict(attempts=attempts,summary=summary),out)


if __name__=="__main__":
    cli(report)
