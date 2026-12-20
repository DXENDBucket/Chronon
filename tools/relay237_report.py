"""Offline proof for the Demo 12 relay. Replay movements, balances and the last committed receiver."""
import argparse
import gzip
import json
from pathlib import Path
import statistics
import struct

import relay237_runs as d
import cooperative228_report as prev
from cooperative228_report import old,check,crc32c,integer,inventory,nbt,numbers,physical,power

SLOT=int(d.SL)
POSITIONS=(*prev.POSITIONS[:5],(519,7),(535,7))
EMPTY=(-1,-1,-1,-1)
MARKS={"hold":["READY","FIRST_WIN","UNCHANGED","ASLEEP"],"confirm":["REOPEN","ONCE"],
       **{arm:["COLD","BROKEN","FILTER","PAID","RETURN"] for arm in d.ARMS}}


def arrays(file):
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    result={}
    for key in (b"ledger",b"power",b"docks",b"stock",b"receipt"):
        typ,v=data[key]
        check(typ==11 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"bad checksum "+key.decode())
        result[key.decode()]=v[:-4]
    return result


def receipt(data):
    magic,*fields=struct.unpack(">4iq",data["receipt"])
    check(magic==0x43480C01,"receipt format")
    return tuple(fields)


def disk(path,stage,winner):
    """Four real chunks, 14 barrels, both comparators and the independent native ledger."""
    hold=stage=="hold"
    file=path/f"{stage}.dat"
    data=arrays(file)
    check(receipt(data)==winner,"persistent receipt")
    check(struct.unpack(">II5Q",data["ledger"])==(0x43480701,0,2,1,3,2,1) and
          power(file)==((3,3,3),()),"line and charges")
    docks=data["docks"]
    check(struct.unpack(">II",docks[:8])==(0x43480702,7) and
          tuple(struct.iter_unpack(">6i",docks[8:]))==tuple((p,x,-60,z,p,2 if p in (4,6) else 3)
          for p,(x,z) in enumerate(POSITIONS)),"layout")
    stock=data["stock"]
    check(struct.unpack(">III4Q",stock[:44])==(0x43480A03,2,2 if hold else 0,2,1,1 if hold else 2,0 if hold else 1),
          "stock counters")
    check(tuple(struct.iter_unpack(">6i",stock[44:92]))==((0,0,SLOT,1,0,4),(6,0,SLOT,0,2 if hold else 1,4)),
          "routing")
    check(tuple(struct.iter_unpack(">5i",stock[92:]))==(((0,SLOT,1,1,0),(4,SLOT,1,0,1)) if hold else ()),
          "remaining credit")
    blocks={}
    entities={}
    for x in (0,1,32,33):
        f=path/(stage+(f"-{x}" if x else "")+".bin")
        root=nbt.compound(nbt.decode(f.read_bytes()))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(x,0),"chunk")
        blocks.update(physical(root))
        for tag in root[b"block_entities"][1][1]:
            pos=tuple(integer(tag,k) for k in (b"x",b"y",b"z"))
            check(pos[0]//16==x and pos[2]//16==0 and pos not in entities,"entity position")
            entities[pos]=tag
    def cells(name):
        return {p for p,v in blocks.items() if v==b"minecraft:"+name}
    check(cells(b"gold_block")=={(x,-60,z) for x,z in POSITIONS},"cores")
    trunk={(7,-61,z) for z in range(2,13)}|{(x,-61,7) for x in range(8,24)}|{(x,-61,7) for x in range(519,536)}
    if hold: trunk.remove((528,-61,7))
    check(cells(b"waxed_copper_block")==trunk,"broken or repaired cable")
    for p,(x,z) in enumerate(POSITIONS):
        for dx in (-1,1):
            box=entities[x+dx,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel")
            expected={}
            if p==1 and dx==-1: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if p==4 and dx==1: expected={0:("minecraft:stone_bricks",1)}
            if p==6 and dx==1:
                expected=dict.fromkeys(range(1 if hold else 2,27),("minecraft:dirt",1))
                if not hold: expected.update({0:("minecraft:deepslate_bricks",1),1:("minecraft:stone_bricks",1)})
            check(inventory(box)==expected,"items "+str((p,dx)))
    check(all(integer(entities[x,-60,7],b"OutputSignal")==1 for x in (25,537)),"comparator states")
    return {k:v for k,v in data.items() if k!="receipt"}


def check_read(line,latest,rev,stock,receipt):
    a=dict(t.split("=") for t in line.split()[2:])
    p=int(a["observe"])
    t=int(a["tick"])
    wave=int(a["wave"])
    ready=int(a["ready"])
    check(int(a["rev"])==rev and int(a["seen"])<=t and wave<=t and int(a["ns"])>=0,"revision and clock")
    check((int(a["winner"]),int(a["bank"]),int(a["item"]),int(a["paid"]))==receipt,"last payment")
    check(a["stock"]==f"{stock.count(1)},{stock.count(2)}","current inventory")
    check(a["now"] in ("WAIT","LIVE","OFFLINE","UNBOUND") and
          int(a["loaded"])==int(a["now"] in ("WAIT","LIVE")) and
          a["updating"] in ("0","1") and a["sim"]==a["spawn"]==a["sync"]=="0","readiness")
    if wave==-1:
        check(a["state"] in ("PENDING","UNBOUND") and a["fresh"] in ("UNKNOWN","STALE")
              and ready==-1,"pending or invalidated")
    else:
        check(latest.get(p)==(wave,int(a["out"]),int(a["in"]),a["state"]),"last real decision")
        mismatch=(a["now"]=="LIVE")==(a["state"]=="CHUNK")
        check(a["fresh"]==("STALE" if mismatch else "KNOWN"),"freshness")
        if a["now"]!="LIVE" or mismatch: check(ready==-1,"false arrival")
        else: check(0<=ready<=wave and ready%8==0,"first usable wave")
    return int(a["req"]),p,int(a["ns"]),a["now"],a["fresh"]


def events(lines,stage,initial=EMPTY):
    hold=stage=="hold"
    final=stage=="confirm"
    check(lines[-1]=="All dimensions are saved" and lines.count("LIVE tickHook=1")==1 and
          [s.split("=")[1].split()[0] for s in lines if s.startswith("LIVE module=")]==d.ten.ORDER,"lifecycle")
    check([s.split("VERIFIED_")[1] for s in lines if "VERIFIED_" in s]==MARKS[stage],"command witnesses")
    hooks=sorted(s for s in lines if s.startswith("LIVE activity="))
    check(hooks==([] if stage=="disabled" else ["LIVE activity=aqu 1","LIVE activity=ddh 2"]),"activity switch")
    ready,=[s for s in lines if s.startswith("LIVE ready")]
    check(("ports=5 in=0,0,0 out=0,0" if hold else "ports=7 in=2,1,3 out=2,1") in ready,"startup")
    ports=5 if hold else 7
    totals=[0]*4 if hold else [2,1,2,1] if final else [2,1,1,0]
    bought=[0]*3 if hold else [2,1,3]
    stock=[0,0] if hold or final else [1,2]   # each bank holds at most one brick
    rules={} if hold else {0:0,6:1 if final else 2}
    logs=[]
    intake=[]
    rejected=[]
    moves={}
    attempts={}
    receipts={}
    latest={}
    states=[]
    obs=[]
    previous=None
    held=old.ZERO
    receipt=initial
    pending=None
    power_row=None
    waves=blocked=0
    for line in lines:
        if line.startswith("LIVE reply observe="):
            obs.append(check_read(line,latest,len(obs)+1,stock,receipt))
        if line.startswith("LIVE reply bound="): ports+=1
        if line.startswith("LIVE reply rejected="):
            check(line.endswith(" reason=RELAY"),"unexpected rejection")
            rejected.append(int(line.split("=")[1].split()[0]))
        if line.startswith("LIVE reply dispatch="):
            arg=line.split()
            p=int(arg[2].split("=")[1])
            check(arg[4:7]==["0","4",str(SLOT)] and arg[3] in ("split","collect"),"warehouse address")
            rules[p]=0 if arg[3]=="split" else ["all","stone","slate"].index(arg[7])
        if line.startswith("LIVE reply outlet=4 direct"): rules.pop(4)
        if line.startswith("LIVE relay="):
            check(pending is None,"duplicate payment")
            pending=numbers(line)
        if line.startswith("LIVE dispatch="):
            row=numbers(line)
            t,p=row[:2]
            check(p in rules and p not in attempts and p not in moves,"attempt order")
            mode=rules[p]
            if not mode:
                # Choose the first empty slot in a tie. Production is one wave after milling.
                a,b=[-1 if kind else 0 for kind in stock]
                target=0 if a==0 else 4 if b==0 else -1
                result=held[4]
                check(p==0 and (not result or target>=0),"production")
            else:
                a,b=[1 if kind==mode else -1 for kind in stock]
                target=0 if a>0 else 4 if b>0 else -1
                result=0 if target<0 else -3 if hold and p==6 else mode
            if result>0:
                check(target in (0,4),"missing destination")
                stock[target//4]=0 if mode else result
                totals[result+1 if mode else result-1]+=1
                logs.append((t,p,target,result))
                if mode:
                    check(pending==[t,p,target,result,stock.count(1),stock.count(2)],"exactly one successful receipt")
                    receipt=(p,target,result,t)
                    pending=None
            if result==-3: blocked+=1
            def cell(k):
                return [int(k==1),int(k==2),int(k!=0)]
            check(row==[t,p,0,4,SLOT,int(not mode),mode,a,b,target,result,*cell(stock[0]),*cell(stock[1])],
                  "intermediate choice "+str((t,p)))
            attempts[p]=row
            check(pending is None,"receipt without a payment")
        if line.startswith("LIVE move="):
            data,label=line.rsplit(",",1)
            row=numbers(data)
            t,p,owner,before,out,taken=row[:6]
            check(p==len(moves) and owner==p and (not p or row[6:13]==old.ZERO),"ordered own line")
            if not hold and not final and p<5: check(label=="CHUNK","western site woken")
            if p in rules and label=="OPEN":
                check(p in attempts and attempts[p][0]==t and attempts[p][10]==out,"dispatch result")
            else:
                check(p not in attempts and out<=0,"bypassed permission")
            if label!="OPEN": check(out==taken==(-1 if label=="POWER" else -2),"cancel or offline")
            if taken>0:
                check(p==0 and hold,"origin")
                intake.append(taken)
                bought[taken-1]+=1
            if p==6 and (not states or states[-1]!=label): states.append(label)
            latest[p]=(t,out,taken,label)
            moves[p]=row
        if line.startswith("LIVE depot="):
            row=numbers(line)
            t,p=row[:2]
            check(p in rules and p==len(moves)-1 and p not in receipts,"depot order")
            mode=rules[p]
            check(row==[moves[p][0],p,0,SLOT,int(not mode),mode,int(stock[0]==1),int(stock[0]==2),
                        int(stock[0]!=0),sum(bool(v) for v in stock),*totals],"running stock")
            receipts[p]=row
        if line.startswith("LIVE power="):
            check(power_row is None,"duplicate energy")
            power_row=numbers(line)
        if not line.startswith("LIVE pipes="): continue
        t,_,_,_,overflow,*counts=numbers(line)
        check(t%8==0 and (previous is None or previous+8==t) and not overflow and
              list(moves)==list(range(ports)) and all(m[0]==t for m in moves.values()) and
              set(receipts)==set(rules),"all work at wave")
        check(counts==[sum(pred(m[4],m[5]) for m in moves.values()) for pred in (
            lambda o,i:i>0,lambda o,i:o>0,lambda o,i:o==-1,lambda o,i:-3 in (o,i),lambda o,i:-2 in (o,i))],
            "move counts")
        held=moves[0][6:13]
        tick,_,burned,lit,cut,charge=power_row
        check(tick==t and 4*burned-3*lit-cut==charge and lit-cut==int(held[3]!=0)
              and bought[2]-burned==held[0] and cut==sum(totals[:2])+sum(held[5:])+int(held[4]!=0),"power")
        for k in (1,2):
            check(bought[k-1]==held[k]+held[k+4]+held[3:5].count(k)+totals[k-1] and
                  totals[k-1]-totals[k+1]==stock.count(k),"conservation")
        previous=t
        waves+=1
        moves.clear()
        attempts.clear()
        receipts.clear()
        power_row=None
    check(waves and not moves and not attempts and not receipts and pending is None and not power_row,"whole waves")
    check(intake==([3,1,3,3,1,2] if hold else []) and rejected==([6,6,2,6] if hold else []),"inputs and invalid commands")
    expected=[(0,0,1),(4,0,1),(0,0,1),(0,4,2)] if hold else [] if final else [(6,4,2),(6,0,1)]
    check([r[1:] for r in logs]==expected,"commit sequence")
    if hold:
        check(logs[0][0]==logs[1][0] and blocked and "POWER" in states and "TARGET" in states and "CUT" in states,
              "contention or veto")
        check(any(s.startswith(f"LIVE dispatch={logs[0][0]},6,0,4,{SLOT},0,1,-1,-1,-1,0,") for s in lines),
              "second port read empty stock")
        check(f"LIVE signal={logs[0][0]+2},4,1" in lines,"first comparator delay")
    if not hold and not final:
        check(states==["CHUNK","CUT","OPEN","CHUNK"],"arrival and departure")
    if stage=="burst":
        check([(r[0],r[1]) for r in obs]==[(n*10+i+k,p) for n in range(6) for i in range(1,6)
              for k,p in ((0,0),(1000,6))],"dual query streams")
        check(all(r[3]=="OFFLINE" for r in obs[::2]) and all(r[3]=="OFFLINE" for r in obs[-10:]),"query wakeup")
    if stage in ("disabled","idle"): check(not obs,"no request control")
    if final: check([r[:2] for r in obs if r[0] in (9,3)]==[(9,6),(3,0),(9,6)],"repeated reads")
    result=dict(stage=stage,waves=waves,blocked=blocked,credit=logs,paid=receipt,states=states,reads=len(obs))
    finished=[numbers(s) for s in lines if s.startswith("LIVE unloaded=")]
    check(sorted(x for _,x in finished)==([0,1,32,33] if hold or final else [32,33]),
          "physical unload or unexpected reload")
    terminal=next((i for i,s in enumerate(lines) if "VERIFIED_ASLEEP" in s or "VERIFIED_RETURN" in s),len(lines)-1)
    check(all(lines.index(f"LIVE unloaded={t},{x}")<terminal for t,x in finished),"unload order")
    result["unloaded"]=finished
    timings=[numbers(s) for s in lines if s.startswith("LIVE handler=")]
    handlers=[ns for kind,ns in timings if kind==1]
    dispatch_ns=[ns for kind,ns in timings if kind==2]
    # Configuring a dual rule calls Dispatch.query once for its own command result.
    check(len(handlers)==len(obs) and len(timings)==len(handlers)+len(dispatch_ns) and
          len(dispatch_ns)==(4 if hold else 0 if final else 31 if stage=="burst" else 1) and
          all(t>=r[2] for t,r in zip(handlers,obs)),
          "handler interval")
    if len(obs)>1:
        result.update(first_ns=obs[0][2],later_median_ns=statistics.median(x[2] for x in obs[1:]),
                      first_handler=handlers[0],later_handler=statistics.median(handlers[1:]))
    if len(dispatch_ns)>1:
        result.update(first_dispatch=dispatch_ns[0],later_dispatch=statistics.median(dispatch_ns[1:]))
    return result


def verify(path):
    meta=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    check(meta["sources"]==d.sources() and meta["flags"]==d.lab.FLAGS and meta["trace"] and
          meta["no_inspect"]==["disabled"],"source or runtime pin")
    check({f.name:d.lab.digest(f) for f in path.iterdir() if f.name!="manifest.json"}==meta["files"],"files")
    def rows(stage):
        return (path/(stage+".txt")).read_text(encoding="ascii").splitlines()
    stock=None
    hold=last=EMPTY
    for stage in ["hold",*d.ARMS,"confirm"]:
        r=events(rows(stage),stage,last if stage=="confirm" else hold)
        image=disk(path,stage,r["paid"])
        if stage=="hold": hold=r["paid"]
        elif stock is None: stock=image
        else: check(image==stock,"different final native image")
        if stage=="burst": last=r["paid"]
        print(r)
    for j,stage in enumerate(old.STAGES):
        old.disk(path,j)
        r=old.events(rows(stage),j)
        if stage=="resume": r["refill"]=prev.intermediate(rows(stage))
        print(r)
    for stage in ("contest","cold"):
        prev.disk(path,stage)
        print(prev.events(rows(stage),stage))
    for stage in (*old.STAGES,"contest","cold"):
        check(receipt(arrays(path/(stage+".dat")))==EMPTY,"legacy routes issued relay receipt")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path,nargs="?",default=d.EXP/"runs")
    verify(parser.parse_args().runs)
