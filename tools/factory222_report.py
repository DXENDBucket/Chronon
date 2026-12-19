"""Replay each two-bank dispatch and check all three saved chunks plus the native ledger."""
import argparse
import gzip
import json
from pathlib import Path
import re
import struct

import factory222_runs as d
from loader_factory import lab,check
from power216_report import power,nbt,integer,inventory,crc32c,physical

STAGES=("produce","resume","restart")
MARKS=(["THIRD","NO_LOAD","RENEWED","VETO","DISCONNECTED","DAMAGED"],["CANCELLED","FILTER","DELIVERED"],["ONCE"])
SPLIT=(0,5,7,3,0)
SLATE=(0,5,7,0,2)
STONE=(5,0,7,0,1)
ZERO=[0]*7
WAITING=[0,0,0,0,0,0,1]


def disk(path,j):
    stage=STAGES[j]
    file=path/f"{stage}.dat"
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    def words(key):
        typ,v=data[key]
        check(typ==11 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"array checksum")
        return v[:-4]
    ledger=words(b"ledger")
    actual=struct.unpack(">II5Q",ledger[:48])
    check(actual==(0x43480701,int(j==0),4,3,7,4,2 if j==0 else 3),"paid")
    check(ledger[48:]==(struct.pack(">8I",0,*WAITING) if j==0 else b""),"held")
    check(power(file)==((7,7,7),()),"energy")
    docks=words(b"docks")
    layout=tuple(struct.iter_unpack(">6i",docks[8:]))
    positions=[(7,4),(7,10),(7,2),(7,12),(23,7),(39,7)]
    check(struct.unpack(">II",docks[:8])==(0x43480702,6) and layout==tuple(
        (p,x,-60,z,p,2 if p==4 and j<2 else 3) for p,(x,z) in enumerate(positions)),"physical ports")
    stock=words(b"stock")
    fmt,r,s,*totals=struct.unpack(">III4Q",stock[:44])
    check((fmt,r,s)==(0x43480A03,2 if j<2 else 0,2 if j==0 else 0),"stock schema")
    check(totals==([4,2,0,0] if j==0 else [4,3,4,3]),"warehouse counters")
    rows=tuple(struct.iter_unpack(">6i",stock[44:44+24*r]))
    expected=((0,0,7,3,0,5),(4,0,7,0,2,5) if j==0 else (4,5,7,0,1,0)) if j<2 else ()
    check(rows==expected,"saved dispatch rules")
    bins=tuple(struct.iter_unpack(">5i",stock[44+24*r:]))
    check(bins==(((0,7,3,3,0),(5,7,3,1,2)) if j==0 else ()),"addressed inventory")
    blocks={}
    entities={}
    for x in range(3):
        file=path/(stage+("-"+str(x) if x else "")+".bin")
        root=nbt.compound(nbt.decode(file.read_bytes()))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(x,0),"chunk")
        blocks.update(physical(root))
        for tag in root[b"block_entities"][1][1]:
            p=tuple(integer(tag,k) for k in (b"x",b"y",b"z"))
            check(p[0]//16==x and p not in entities,"entity position")
            entities[p]=tag
    def cells(name):
        return {p for p,v in blocks.items() if v==b"minecraft:"+name}
    check(cells(b"gold_block")=={(x,-60,z) for x,z in positions},"cores")
    check(cells(b"waxed_copper_block")=={(7,-61,z) for z in range(2,13)}|{(x,-61,7) for x in range(8,40)},"cables")
    check((23,-60,11) in cells(b"cobblestone"),"renewable source")
    for i,(x,z) in enumerate(positions):
        for dx in (-1,1):
            box=entities[x+dx,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel type")
            if i==0 and dx==-1:
                coal,=box[b"Items"][1][1]
                check(integer(coal,b"Slot",1)==3 and coal[b"id"]==(8,b"minecraft:coal") and integer(coal,b"count")==1 and
                      integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==222,"component safety")
                continue
            expected={}
            if i==1 and dx==-1: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if i==4 and dx==1:
                expected=dict.fromkeys(range(27),("minecraft:dirt",1))
                if j: expected.update({0:("minecraft:deepslate_bricks",3),1:("minecraft:stone_bricks",4)})
            check(inventory(box)==expected,"physical inventory")
    check(integer(entities[25,-60,7],b"OutputSignal")==1,"comparator")


def numbers(row):
    return list(map(int,row.partition("=")[2].split(",")))


def events(lines,j):
    check([s.split("VERIFIED_")[1] for s in lines if "VERIFIED_" in s]==MARKS[j],"harness checks")
    check([s.split("=")[1].split()[0] for s in lines if s.startswith("LIVE module=")]==d.ORDER and
          lines.count("LIVE tickHook=1")==1 and lines[-1]=="All dimensions are saved","lifecycle")
    ready,=[r for r in lines if r.startswith("LIVE ready")]
    check("mode="+("scan" if j==1 else "empty") in ready and
          ("in=0,0,0 out=0,0" if not j else "in=4,3,7 out=4,"+str(j+1)) in ready,"restart")
    bins={0:[3,0],5:[1,2]} if j==1 else {0:[0,0],5:[0,0]}
    expected=[3]*7+[1]*4+[2]*3
    intake=expected[:] if j else []
    rules={} if not j else {0:SPLIT,4:SLATE if j==1 else STONE}
    ids=set(range(6 if j else 5))
    held=WAITING if j==1 else ZERO
    free=j==2
    last=None
    moves={}
    dispatch={}
    receipts={}
    log=[]
    count=veto=blocked=0
    total=[4,2,0,0] if j==1 else [4,3,4,3] if j==2 else [0]*4
    for line in lines:
        if "VERIFIED_CANCELLED" in line: free=True
        if line.startswith("LIVE reply bound="): ids.add(int(line[17]))
        if line.startswith("LIVE reply unbound=4"):
            ids.remove(4)
            rules.pop(4)
        if line.startswith("LIVE reply outlet=0 direct"): rules.pop(0)
        if line.startswith("LIVE reply dispatch="):
            p=int(line.split("=")[1][0])
            label=line.split()[3]
            if label=="off":
                check(p not in rules,"reset")
                continue
            a,b,slot,option=line.split()[4:8]
            rules[p]=(int(a),int(b),int(slot),int(option) if label=="split" else 0,
                      ["all","stone","slate"].index(option) if label=="collect" else 0)
            check(rules[p] in (SPLIT,SLATE,STONE),"command")
        if line.startswith("LIVE dispatch="):
            row=numbers(line)
            check(row[1] not in dispatch and row[1] not in moves,"duplicate or late attempt")
            dispatch[row[1]]=row
        if line.startswith("LIVE move="):
            fields=line.partition("=")[2].split(",")
            p=int(fields[1])
            check(p not in moves,"duplicate port")
            moves[p]=[*map(int,fields[:-1]),fields[-1]]
        if line.startswith("LIVE depot="):
            row=numbers(line)
            check(moves and row[1]==next(reversed(moves)) and row[1] not in receipts,"orphan receipt")
            receipts[row[1]]=row
        if line.startswith("LIVE power="): energy=numbers(line)
        if not line.startswith("LIVE pipes="): continue
        t,groups,copper,_,overflow,taken,sent,cancelled,stalled,offline=numbers(line)
        check(t%8==0 and (last is None or last+8==t) and not overflow and list(moves)==sorted(ids),"clock or order")
        last=t
        count+=1
        for p,(tick,index,owner,before,out,received,*state) in moves.items():
            after=state[:7]
            label=state[-1]
            check((tick,index,owner)==(t,p,p),"port identity")
            if p:
                check(after==ZERO and before==0 and received<=0,"unexpected intake")
            elif received>0:
                intake.append(received)
                check(intake==expected[:len(intake)],"slot order")
            if label=="POWER":
                check(out==received==-1 and p not in dispatch,"redstone")
                if p!=1: veto+=1
            def balance(bank):
                return [*bins[bank],3 if sum(bins[bank]) else 0]
            def receipt():
                a,_,slot,cap,f=rules[p]
                cells=sum(bool(sum(row)) for row in bins.values())
                check(receipts.pop(p,None)==[t,p,a,slot,cap,f,*balance(a),cells,*total],"warehouse receipt")
            if p not in rules or label!="OPEN":
                check(p not in dispatch and out<=0,"unauthorized delivery")
                if p in rules: receipt()
                continue
            a,b,slot,cap,f=rules[p]
            def score(bank):
                if bank==5 and (copper!=43 or moves[5][-1]!="OPEN"): return -1
                row=bins[bank]
                n=sum(row) if f==0 else row[f-1]
                return n if (n<cap if cap else n>0) else -1
            x,y=score(a),score(b)
            candidates=[k for k in (a,b) if score(k)>=0]
            target=(min if cap else max)(candidates,key=score) if candidates else -1
            if cap:
                # The old mill stage completes just before the current outlet.
                kind=1 if held[5] or held[4]==1 else 2 if held[6] or held[4]==2 else 0
                result=0 if not kind else kind if target>=0 else -3
            else: result=0 if target<0 else f if free else -3
            check(result==out,"wrong physical result at "+str(t))
            if result>0:
                bins[target][result-1]+=1 if cap else -1
                total[result-1 if cap else result+1]+=1
                log.append((p,target,result))
            if out==-3: blocked+=1
            check(dispatch.pop(p,None)==[t,p,a,b,slot,cap,f,x,y,target,out,*balance(a),*balance(b)],"selection at "+str(t))
            receipt()
        check(not receipts and not dispatch and [taken,sent,cancelled,stalled,offline]==[
            sum(predicate(m[4],m[5]) for m in moves.values()) for predicate in (
            lambda o,i:i>0,lambda o,i:o>0,lambda o,i:o==-1,lambda o,i:-3 in (o,i),lambda o,i:-2 in (o,i))],"counters")
        held=moves[0][6:13]
        _,_,burned,lit,cut,charge=energy
        check(energy[0]==t and 4*burned-3*lit-cut==charge and lit-cut==int(held[3]!=0) and
              intake.count(3)-burned==held[0] and cut==sum(total[:2])+sum(held[5:])+int(held[4]!=0),"energy")
        for k in (1,2):
            check(intake.count(k)==held[k]+held[k+4]+held[3:5].count(k)+total[k-1] and
                  total[k-1]-total[k+1]==sum(row[k-1] for row in bins.values()),"material balance")
        moves.clear()
    expected_log=([(0,0,1)]*3+[(0,5,1)]+[(0,5,2)]*2,
                  [(4,5,2),(0,5,2),(4,5,2),(4,5,2),(4,0,1),(4,0,1),(4,5,1),(4,0,1)],[])
    check(not moves and log==expected_log[j] and (j==2 or veto and blocked),"phase outcome")
    return dict(stage=STAGES[j],waves=count,veto=veto,blocked=blocked,positive=len(log))


def verify(path):
    manifest=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    check(manifest["sources"]==d.sources(),"source hashes")
    for key,sha in manifest["files"].items():
        check(lab.digest(path/key)==sha,"file hash "+key)
    for j,stage in enumerate(STAGES):
        disk(path,j)
        print(events((path/(stage+".txt")).read_text(encoding="ascii").splitlines(),j))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    verify(p.parse_args().runs)
