"""Check Demo 11 through the #222 replay, last-item races, cold files and inspect traffic."""
import argparse
import gzip
import json
from pathlib import Path
import re
import struct

import cooperative228_runs as d
import factory222_report as old
from factory222_report import check,crc32c,integer,inventory,nbt,numbers,physical,power

POSITIONS=((7,4),(7,10),(7,2),(7,12),(23,7),(39,7),(160007,7))
RULES={0:(3,0),2:(0,2),4:(0,2)}
MARKS={
    "contest":["AWAKE","STILL_ASLEEP","CANCELLED","WINNER","UNCHANGED","FALLTHROUGH","NO_COPY"],
    "cold":["NOT_RELOADED","REMEMBERED","FINAL"]}
MARKS["disabled"]=MARKS["cold"]
# Port, required state, optional last motor verdict, optional output.
CONTEST=[(6,"UNBOUND"),(6,"OPEN"),(6,"CHUNK"),(4,"CUT"),(5,"BARREL"),(4,"TARGET"),(4,"OPEN"),
         (0,"OPEN","PAUSE"),(0,"OPEN","FILTER"),(0,"OPEN","ENERGY"),(0,"POWER","OFFLINE"),
         (4,"POWER"),(2,"OPEN",None,-3),(5,"CORE"),(5,"OPEN")]
COLD=[(6,"CHUNK"),(6,"OPEN"),(6,"CHUNK")]


def disk(path,stage):
    """Compare materialized blocks and components with the independently predicted end state."""
    file=path/f"{stage}.dat"
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    def words(key):
        kind,v=data[key]
        check(kind==11 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"array CRC "+key.decode())
        return v[:-4]
    check(struct.unpack(">II5Q",words(b"ledger"))==(0x43480701,0,5,4,9,5,4),"no line debt")
    check(power(file)==((9,9,9),((0,0,0,2,0),)),"grid and recipe")
    docks=words(b"docks")
    check(struct.unpack(">II",docks[:8])==(0x43480702,7) and
          tuple(struct.iter_unpack(">6i",docks[8:]))==tuple((p,x,-60,z,p,2 if p in (2,4) else 3)
          for p,(x,z) in enumerate(POSITIONS)),"layout")
    stock=words(b"stock")
    check(struct.unpack(">III4Q",stock[:44])==(0x43480A03,3,0,5,4,5,4) and
          tuple(struct.iter_unpack(">6i",stock[44:]))==tuple((i,0,7,*r,5) for i,r in RULES.items()),
          "storage and rules")
    blocks={}
    entities={}
    for cx,suffix in [(0,""),(1,"-1"),(2,"-2"),(10000,"-remote")]:
        root=nbt.compound(nbt.decode((path/(stage+suffix+".bin")).read_bytes()))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(cx,0),"chunk identity")
        blocks.update(physical(root))
        for tag in root[b"block_entities"][1][1]:
            pos=tuple(integer(tag,k) for k in (b"x",b"y",b"z"))
            check(pos[0]//16==cx and pos[2]//16==0 and pos not in entities,"entity position")
            entities[pos]=tag
    def cells(name):
        return {p for p,v in blocks.items() if v==b"minecraft:"+name}
    check(cells(b"gold_block")=={(x,-60,z) for x,z in POSITIONS},"cores")
    check(cells(b"waxed_copper_block")=={(7,-61,z) for z in range(2,13)}|
          {(x,-61,7) for x in range(8,40)},"cables")
    for i,(x,z) in enumerate(POSITIONS):
        for dx in (-1,1):
            box=entities[x+dx,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel type")
            if i==0 and dx==-1:
                coal,=box[b"Items"][1][1]
                check(integer(coal,b"Slot",1)==3 and coal[b"id"]==(8,b"minecraft:coal") and
                      integer(coal,b"count")==1 and
                      integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==222,
                      "component safety")
                continue
            expected={}
            if i==1 and dx==-1: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if i in (2,4) and dx==1:
                expected=dict.fromkeys(range(27),("minecraft:dirt",1))
                expected[0]=("minecraft:stone_bricks",1)
                if i==4: expected.update({0:("minecraft:deepslate_bricks",4),1:("minecraft:stone_bricks",4)})
            check(inventory(box)==expected,"physical inventory "+str((i,dx)))
    check(all(integer(entities[p],b"OutputSignal")==1 for p in ((9,-60,2),(25,-60,7))),"comparator")


def intermediate(lines):
    # Preserve the hidden 1 -> 2 -> 1 transition in #222, originally at tick 296.
    rows=[numbers(s) for s in lines if s.startswith("LIVE dispatch=")]
    ticks=[a[0] for a,b in zip(rows,rows[1:]) if a[0]==b[0] and
           a[1:]==[0,0,5,7,3,0,-1,2,5,2,3,0,3,1,2,3] and
           b[1:]==[4,0,5,7,0,2,-1,2,5,2,3,0,3,1,1,3]]
    check(len(ticks)==1,"missing intermediate refill")
    return ticks[0]


def inspect(lines,stage):
    latest={}
    expected=COLD if stage=="cold" else CONTEST
    sequence=[]
    replies=[]
    clock=-1
    for s in lines:
        if s.startswith("LIVE move="):
            data,label=s.rsplit(",",1)
            t,p,owner,_,out,received,*_=numbers(data)
            latest[p]=(t,owner,out,received,label)
        if not s.startswith("LIVE reply inspect="): continue
        args=dict(token.split("=") for token in s.split()[2:])
        labels={"state","stage","chunk"}
        metrics="inspect req rev tick wave line in out seen loaded sim spawn sync ns".split()
        check(set(args)==set(metrics)|labels and len(s.split())==2+len(args),"reply schema")
        p,req,rev,t,wave,owner,received,out,seen,loaded,sim,spawn,sync,ns=[int(args[k]) for k in metrics]
        state=args["state"]
        reason=args["stage"]
        check(rev==len(replies)+1 and t>=clock and ns>=0,"reply version or clock")
        clock=t
        check(seen==-1 or 0<=seen<=t,"observation clock")
        check((sim,spawn,sync)==(0,0,0),"no players at these ports")
        check(loaded in (0,1) and reason in ("PAUSE","FILTER","ENERGY","WORK","FULL","OFFLINE","IDLE","PENDING"),
              "invalid observations")
        if state=="UNBOUND":
            check((p,owner,seen,args["chunk"],loaded)==(6,-1,-1,"0,0",0),"unbound")
        else:
            x,z=POSITIONS[p]
            check(args["chunk"]==f"{x//16},{z//16}" and owner>=0,"bound chunk")
        if state in ("PENDING","UNBOUND"):
            check((wave,out,received,reason)==(-1,-2,-2,"PENDING"),"unpublished observation")
        else:
            check(wave<=t and reason!="PENDING" and latest.get(p)==(wave,owner,out,received,state),
                  "stale or fabricated transfer")
        if not sequence or req!=sequence[-1]: sequence.append(req)
        replies.append((req,p,state,reason,out,owner,loaded,ns))
    if stage=="disabled":
        check(not replies,"observations while disabled")
        return 0
    check(sequence==list(range(1,len(expected)+1))+([21,19,21] if stage=="contest" else []),"request order")
    for j,rule in enumerate(expected,1):
        _,p,state,reason,out,owner,loaded,_=[r for r in replies if r[0]==j][-1]
        check((p,state)==rule[:2] and (len(rule)<3 or rule[2] is None or reason==rule[2]) and
              (len(rule)<4 or out==rule[3]),"expected reply "+str(j))
        if p==6: check(loaded==int(state=="OPEN"),"live loaded bit")
        if p==4: check(owner==(5 if j in (4,6) else 4),"route change")
    if stage=="contest":
        check([(r[0],r[1]) for r in replies[-3:]]==[(21,2),(19,4),(21,2)],"final reads")
    return len(replies)


def events(lines,stage):
    check([s.split("VERIFIED_")[1] for s in lines if "VERIFIED_" in s]==MARKS[stage],"command assertions")
    check([s.split("=")[1].split()[0] for s in lines if s.startswith("LIVE module=")]==d.ten.ORDER and
          lines.count("LIVE tickHook=1")==1 and lines[-1]=="All dimensions are saved","lifecycle")
    ready,=[s for s in lines if s.startswith("LIVE ready")]
    cold=stage!="contest"
    check(("ports=7 in=5,4,9 out=5,4" if cold else "ports=6 in=4,3,7 out=4,3") in ready and
          "active=0 records=0 players=0 mode=empty cells=0" in ready,"restart")
    replies=inspect(lines,stage)
    total=[5,4,5,4] if cold else [4,3,4,3]
    paid=[5,4,9] if cold else [4,3,7]
    rules=RULES.copy() if cold else {}
    route=4
    ports=7 if cold else 6
    held=old.ZERO
    stock=[0,0]
    moves={}
    dispatch={}
    receipts={}
    wins=[]
    received=[]
    remote=[]
    last=None
    count=stalls=0
    energy=None
    for s in lines:
        if s.startswith("LIVE reply bound=6 "): ports=7
        if s.startswith("LIVE reply port=4 line="): route=int(s.split()[3].split("=")[1])
        if s.startswith("LIVE reply dispatch="):
            p=int(s.split()[2].split("=")[1])
            label,a,b,slot,opt=s.split()[3:8]
            check((a,b,slot)==("0","5","7") and p in RULES,"address")
            rules[p]=(int(opt),0) if label=="split" else (0,["all","stone","slate"].index(opt))
        if s.startswith("LIVE dispatch="):
            row=numbers(s)
            check(row[1] not in dispatch and row[1] not in moves,"dispatch order")
            dispatch[row[1]]=row
        if s.startswith("LIVE move="):
            data,label=s.rsplit(",",1)
            row=numbers(data)
            check(row[1] not in moves,"duplicate transfer")
            moves[row[1]]=[*row,label]
        if s.startswith("LIVE depot="):
            row=numbers(s)
            check(moves and row[1]==next(reversed(moves)) and row[1] not in receipts,"receipt order")
            receipts[row[1]]=row
        if s.startswith("LIVE power="):
            check(energy is None,"duplicate energy")
            energy=numbers(s)
        if not s.startswith("LIVE pipes="): continue
        t,_,_,_,overflow,*counts=numbers(s)
        check(not overflow and t%8==0 and (last is None or t==last+8) and
              list(moves)==list(range(ports)),"clock or port order")
        last=t
        count+=1
        if 6 in moves and (not remote or moves[6][-1]!=remote[-1]): remote.append(moves[6][-1])
        for p,(tick,index,owner,before,out,taken,*tail) in moves.items():
            label=tail[-1]
            check((tick,index,owner)==(t,p,route if p==4 else p),"address and route")
            if p:
                check(tail[:7]==old.ZERO and before==0 and taken<=0,"other factory")
            elif taken>0:
                received.append(taken)
                paid[taken-1]+=1
            if label!="OPEN":
                check(out==taken==(-1 if label=="POWER" else -2),"port not available")
            if p not in rules:
                check(p not in dispatch and out<=0,"direct delivery")
                continue
            cap,f=rules[p]
            def balance():
                return [*stock,3 if sum(stock) else 0]
            if label=="OPEN":
                if cap:
                    check((p,cap,f)==(0,3,0),"depositor")
                    a,b=sum(stock),0 if moves[5][-1] in ("OPEN","POWER") else -1
                    target=5 if b>=0 and a>b else 0
                    result=held[4]
                    check(not result or target==0,"unexpected extra item")
                else:
                    check(p in (2,4) and f in (1,2),"collector")
                    a,b=stock[f-1] or -1,-1
                    target=0 if a>0 else -1
                    # p2 can receive stone, but has no compatible slot for slate.
                    result=0 if a<0 else -3 if p==2 and f==2 else f
                check(result==out,"attempt at "+str(t))
                if result>0:
                    stock[result-1]+=1 if cap else -1
                    total[result-1 if cap else result+1]+=1
                    wins.append((t,p,result))
                if result==-3: stalls+=1
                check(dispatch.pop(p,None)==[t,p,0,5,7,cap,f,a,b,target,out,*balance(),0,0,0],
                      "observable stock at "+str((t,p)))
            check(receipts.pop(p,None)==[t,p,0,7,cap,f,*balance(),int(bool(sum(stock))),*total],"receipt")
        check(not dispatch and not receipts and counts==[
            sum(predicate(m[4],m[5]) for m in moves.values()) for predicate in (
            lambda o,i:i>0,lambda o,i:o>0,lambda o,i:o==-1,lambda o,i:-3 in (o,i),lambda o,i:-2 in (o,i))],
            "wave totals")
        held=moves[0][6:13]
        tick,_,burned,lit,cut,charge=energy
        check(tick==t and 4*burned-3*lit-cut==charge and lit-cut==int(held[3]!=0) and
              paid[2]-burned==held[0] and cut==sum(total[:2])+sum(held[5:])+int(held[4]!=0),"energy")
        for k in (1,2):
            check(paid[k-1]==held[k]+held[k+4]+held[3:5].count(k)+total[k-1] and
                  total[k-1]-total[k+1]==stock[k-1],"material")
        energy=None
        moves.clear()
    check(not moves and not dispatch and not receipts and not energy and count and not sum(stock),"complete trace")
    check(paid==[5,4,9] and total==[5,4,5,4] and received==([] if cold else [1,3,3,2]),"intake")
    observations=[numbers(s) for s in lines if s.startswith("LIVE signal=")]
    signals=[a for a in observations if a[1]==2]
    check(signals and signals[0][2]==int(cold) and
          [a[2] for a in observations if a[1]==4]==[1],"initial comparators")
    if cold:
        check(not wins and not stalls and len(signals)==1,"no replay after cold start")
        check(remote in (["CHUNK","OPEN","CHUNK"],["OPEN","CHUNK"]),"cold unload")
    else:
        check(remote==["OPEN","CHUNK"],"unload")
        check([w[1:] for w in wins]==[(0,1),(2,1),(0,2),(4,2)] and
              wins[0][0]==wins[1][0] and wins[2][0]<wins[3][0] and stalls>=2,"contention")
        def two(t):
            return [numbers(s)[1:11] for s in lines if s.startswith(f"LIVE dispatch={t},") and
                    numbers(s)[1] in (2,4)]
        check(two(wins[0][0])==[[2,0,5,7,0,1,1,-1,0,1],[4,0,5,7,0,1,-1,-1,-1,0]],"last stone")
        check(two(wins[3][0])==[[2,0,5,7,0,2,1,-1,0,-3],[4,0,5,7,0,2,1,-1,0,2]],"last slate")
        check(signals[1:]==[[wins[0][0]+2,2,1]],"comparator delay")
    return dict(stage=stage,waves=count,blocked=stalls,positive=wins,replies=replies)


def ticket(lines,arm):
    """After dropping the same force ticket, inspect across 64 game ticks."""
    check(lines[-1]=="All dimensions are saved" and lines.count("[Server] VERIFIED_AFTER_64")==1,
          "ticket witness")
    ready,=[s for s in lines if s.startswith("LIVE ready")]
    check("ports=7 in=5,4,9 out=5,4 active=0 records=0 players=0" in ready,"paired stock")
    samples=[]
    moves=[]
    for s in lines:
        if s.startswith("LIVE move="):
            data,label=s.rsplit(",",1)
            row=numbers(data)
            check(row[1:4]==[6,6,0] and label in ("OPEN","CHUNK") and
                  row[4:6]==([0,0] if label=="OPEN" else [-2,-2]) and not any(row[6:]),"remote activity")
            check(not moves or row[0]==moves[-1][0]+8,"trace gap")
            moves.append((row[0],label))
        if not s.startswith("LIVE reply inspect="): continue
        args=dict(token.split("=") for token in s.split()[2:])
        p,req,rev,t,wave,loaded,sim,spawn,sync=(int(args[k]) for k in
            "inspect req rev tick wave loaded sim spawn sync".split())
        check(p==6 and rev==len(samples)+1 and args["chunk"]=="10000,0" and
              not (sim or spawn or sync) and (not samples or t>=samples[-1][1]),"remote read")
        if moves:
            check(moves[-1]==(wave,args["state"]),"remote stale read")
        samples.append((req,t,loaded,args["state"]))
    check(bool(moves)==(arm!="normal"),"wrong observer")
    check([a[0] for i,a in enumerate(samples) if not i or samples[i-1][0]!=a[0]]==[1,2,3],
          "ordered load cycle")
    before,awake,after=([s for s in samples if s[0]==k] for k in (1,2,3))
    check(before[-1][2:]==(0,"CHUNK") and awake[-1][2:]==(1,"OPEN"),"activation")
    span=after[-1][1]-after[0][1]
    check(span>=64,"release window")
    released=[a[1]-after[0][1] for a in after if not a[2]]
    if arm=="legacy":
        check(all(a[2:]==(1,"OPEN") for a in after),"legacy pin not reproduced")
    else:
        check(released and after[-1][3]=="CHUNK" and
              all(not a[2] for a in after if a[1]>=after[0][1]+released[0]),"unload failed")
    return dict(arm=arm,start=after[0][1],span=span,samples=len(after),first_unloaded=min(released,default=None))


def verify(path):
    meta=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    check(meta["sources"]==d.sources() and meta["flags"]==d.lab.FLAGS and meta["trace"] and
          meta["no_inspect"]==["disabled"] and meta["arms"]==d.ARMS,"source or runtime pin")
    check({f.name:d.lab.digest(f) for f in path.iterdir() if f.name!="manifest.json"}==meta["files"],"files")
    for j,stage in enumerate(old.STAGES):
        old.disk(path,j)
        lines=(path/(stage+".txt")).read_text(encoding="ascii").splitlines()
        result=old.events(lines,j)
        if stage=="resume": result["refill"]=intermediate(lines)
        print(result)
    for stage in MARKS:
        hooks=(path/f"{stage}-hooks.txt").read_text(encoding="ascii").splitlines()
        check(sorted(hooks)==([] if stage=="disabled" else ["LIVE activity=aqu 1","LIVE activity=ddh 2"]),
              "required activity hooks")
        disk(path,stage)
        print(events((path/f"{stage}.txt").read_text(encoding="ascii").splitlines(),stage))
    for arm in d.ARMS:
        print(ticket((path/f"ticket-{arm}.txt").read_text(encoding="ascii").splitlines(),arm))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path,nargs="?",default=d.EXP/"runs")
    verify(parser.parse_args().runs)
