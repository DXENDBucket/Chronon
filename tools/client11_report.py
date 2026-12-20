"""Reconcile the two clients, the ordered server events, the ledger and the two saved chunks."""
from qa_pointer import sources_match
from argparse import ArgumentParser
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile

import client11_play as d
from client11_play import check,lab
from power216_report import power,nbt,integer,inventory,crc32c,physical

STATES=("visit","cold")
MARKS=("SURVIVAL_CHRONONTEST SURVIVAL_CHRONONTWO TOGETHER TRUNK LOCK_AIR KIT BROKEN "
       "SALVAGED FUEL RAW VETO CUT REPAIRED ARRIVED AXE DISMANTLED TAKEN REBUILT_AIR REBUILT "
       "PLACED_AIR PLACED SURVIVAL_CHRONONTWO RECONNECTED",
       "SURVIVAL_CHRONONTWO COLD SECOND_AIR SECOND")
CENTERS=((7,4),(7,10),(7,2),(7,12),(23,7))
DIAGNOSTICS=(("west","east","east","east","west","reconnect"),("cold",))


def disk(path,step):
    name=STATES[step]
    file=path/f"{name}.dat"
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    def words(key):
        tag,raw=data[key]
        check(tag==11 and crc32c(raw[:-4])==int.from_bytes(raw[-4:],"big"),"bad "+str(key))
        return raw[:-4]
    check(struct.unpack(">II5Q",words(b"ledger"))==(0x43480701,0,2,0,2,2,0),"payment and output")
    check(power(file)==((2,2,2),((0,0,0,1,0),)),"fuel, recipe and charge")
    layout=words(b"docks")
    check(struct.unpack(">II",layout[:8])==(0x43480702,5) and tuple(struct.iter_unpack(">6i",layout[8:]))==
          tuple((i,x,-60,z,i,3) for i,(x,z) in enumerate(CENTERS)),"bound docks")
    stock=words(b"stock")
    check(struct.unpack(">III4Q",stock[:44])==(0x43480A03,2,0,2,0,2,0),"bank totals")
    check(tuple(struct.iter_unpack(">6i",stock[44:]))==((0,0,7,1,0,4),(4,0,7,0,1,4)),"two saved rules")
    blocks={}
    entities={}
    for x in (0,1):
        root=nbt.compound(nbt.decode((path/f"{name}-{x}.bin").read_bytes()))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(x,0),"chunk")
        blocks.update(physical(root))
        for entity in root[b"block_entities"][1][1]:
            where=tuple(integer(entity,k) for k in (b"x",b"y",b"z"))
            check(where not in entities and where[0]//16==x,"block entity")
            entities[where]=entity
    def positions(block):
        return {k for k,v in blocks.items() if v==b"minecraft:"+block}
    check(positions(b"gold_block")=={(x,-60,z) for x,z in CENTERS},"five centers")
    check(positions(b"waxed_copper_block")==
          {(x,-61,7) for x in range(8,24)}|{(7,-61,z) for z in range(2,13)},"repaired trunk")
    check((27,-60,5) in positions(b"stone_bricks") and
          blocks[28,-60,5]==(b"minecraft:stone_bricks" if step else b"minecraft:air"),"built products")
    for i,(x,z) in enumerate(CENTERS):
        for delta in (-1,1):
            box=entities[x+delta,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel")
            expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)} if i==1 and delta==-1 else {}
            check(inventory(box)==expected,"barrel contents")
    check(not inventory(entities[6,-59,4]) and integer(entities[25,-60,7],b"OutputSignal")==0,"hopper and comparator")
    for who in ("west","east"):
        player=nbt.compound((path/f"{name}-{who}.nbt").read_bytes())
        check(not player[b"EnderItems"][1][1] and integer(player,b"playerGameType")==0,"survival")
        tool,*rest=player[b"Inventory"][1][1]
        expected=b"minecraft:iron_pickaxe" if who=="west" else b"minecraft:iron_axe"
        check(integer(tool,b"Slot",1)==0 and tool[b"id"]==(8,expected) and
              integer(tool,b"count")==1 and integer(tool[b"components"][1],b"minecraft:damage")==1,"salvage")
        goods=inventory({b"Items":(9,(10,rest))})
        if step or who=="west": check(not goods,"retained product")
        else: check(goods in ({1:("minecraft:stone_bricks",1)},{2:("minecraft:stone_bricks",1)}),"retained product")
    return data


def inspect(replies,clients,step,rows):
    expected=DIAGNOSTICS[step]
    readings=[r for r in replies if r.startswith("inspect=")]
    check(len(readings)==len(expected),"unexpected query")
    pending={key:[r for r in record["replies"] if r.startswith("inspect=")] for key,record in clients.items()}
    costs=[]
    last=-1
    samples={}
    for row in rows:
        if row.startswith("LIVE move="):
            raw,state=row.split("=")[1].rsplit(",",1)
            t,p,owner,before,out,received,*_=map(int,raw.split(","))
            samples[t,p]=(owner,state,received,out)
    for i,(r,key) in enumerate(zip(readings,expected)):
        check(pending[key] and pending[key].pop(0)==r,"wrong client")
        blocked=not step and i==1
        port=0 if key in ("west","reconnect") or blocked else 4
        req=expected[:i].count(key)+1
        lock=not step and i==0
        m=re.fullmatch(r"inspect=(\d+) req=(\d+) rev=(\d+) tick=(\d+) wave=(\d+) line=(\d+) "
            r"state=(\w+) in=(-?\d+) out=(-?\d+) chunk=(\d+),0 seen=(\d+) loaded=1 sim=1 "
            r"spawn=([01]) sync=([01]) stage=(\w+) ns=(\d+)",r)
        check(m,"diagnostic fields")
        check(tuple(map(int,m.groups()[:3]))==(port,req,i+1) and int(m[6])==port and int(m[10])==port//4,
              "diagnostic identity")
        check(m[7]==("POWER" if lock else "OPEN") and m[14]=="IDLE","diagnostic reason")
        tick,wave,seen=map(int,m.group(4,5,11))
        check(samples.get((wave,port))==(int(m[6]),m[7],int(m[8]),int(m[9])),"input and output")
        if blocked: check(m[9]=="-3","undetected blockage")
        check(last<=tick and wave%8==0 and 0<=tick-wave<=8 and 0<=tick-seen<=1,"observation order")
        last=tick
        costs.append(int(m[15]))
    check(not any(pending[k] for k in expected),"unpublished diagnostic")
    return costs


def numbers(s):
    return tuple(map(int,s.split("=")[1].split(",")))


def waves(rows,step):
    # A route is selected afresh at each outlet. Verify the physical movement and
    # both warehouse balances *before* reading the next port, even within one wave.
    totals=[0,0]
    intake=[]
    transfers=[]
    moves=[]
    selected={}
    burned=kiln=mill=step*2
    fuel=raw=step*2
    delivered=step*2
    charge=0
    blocked=detached=0
    last=None
    count=0
    for row in rows:
        if row.startswith("LIVE burn="):
            tick,p,left,battery=numbers(row)
            burned+=1
            charge+=4
            check((p,left,battery)==(0,fuel-burned,charge),"fuel debit")
        if row.startswith("LIVE motor="):
            tick,p,finished,cut,recipe,smelt,*inventory=numbers(row)
            check(p==0 and cut in (-1,0) and smelt in (-1,0) and recipe in (0,1),"motor identity")
            mill+=cut==0
            kiln+=smelt==0
            charge-=(cut==0)+3*(smelt==0)
            check(charge>=0 and sum(inventory)==fuel-burned+raw-delivered,"motor balance")
        if row.startswith("LIVE power="):
            tick,checks,*summary=numbers(row)
            check(summary==[burned,kiln,mill,charge],"energy balance")
        if row.startswith("LIVE dispatch="):
            t,p,a,b,slot,cap,f,u,v,target,out,*values=numbers(row)
            check(p in (0,4) and p not in selected and (a,b,slot)==(0,4,7) and
                  (cap,f)==((1,0) if p==0 else (0,1)),"rule in force")
            if p==0:
                check(u==(-1 if totals[0] else 0) and v in ((-1,) if totals[1] else (0,-1)),"split scores")
                expected=0 if u==0 else 4 if v==0 else -1
                if out==-3: blocked+=1
            else:
                check((u,v)==tuple(1 if n else -1 for n in totals),"collection filter")
                expected=0 if u>0 else 4 if v>0 else -1
            check(target==expected and out in ((0,-3) if target<0 and not p else
                (0,) if target<0 else (0,1) if not p else (1,)),"winning bank")
            if out==1:
                totals[target//4]+=1 if not p else -1
                transfers.append((p,target))
            check(values==[totals[0],0,totals[0],totals[1],0,totals[1]],"intermediate stock")
            selected[p]=(t,out)
        if row.startswith("LIVE move="):
            body,state=row.split("=")[1].rsplit(",",1)
            t,p,owner,before,out,received,*held=map(int,body.split(","))
            check(p==owner==len(moves) and state in ("OPEN","POWER","BARREL"),"port order")
            if state=="BARREL":
                check(out==received==-2 and p==4 and p not in selected,"detached")
                detached+=1
            if state=="POWER": check(out==received==-1 and p not in selected,"redstone")
            if p in selected: check(selected.pop(p)==(t,out),"dispatch result")
            else: check(out<=0,"missing dispatch")
            if received>0:
                check(p==0,"input dock")
                intake.append(received)
            if p==0:
                check(before==fuel-burned+raw-delivered,"before transfer")
                fuel+=received==3
                raw+=received==1
                delivered+=out==1
                check(min(held)>=0 and held[0]==fuel-burned and sum(held[1:7])==raw-delivered,"line balance")
            else: check(before==0 and not any(held[:7]),"inactive line")
            moves.append(t)
        if row.startswith("LIVE pipes="):
            t=numbers(row)[0]
            check(t%8==0 and (last is None or t==last+8) and moves==[t]*5 and not selected,"wave gap")
            last=t
            count+=1
            moves.clear()
    check(not selected and not moves and count>0,"partial wave")
    check((burned,kiln,mill,fuel,raw,delivered,charge)==(2,2,2,2,2,2,0),"final payment")
    check(intake==([] if step else [3,3,1,1]) and transfers==([] if step else [(0,0),(0,4),(4,0),(4,4)]) and
          totals==[0,0] and bool(blocked)==bool(detached)==(not step),"stock flow")
    return count,blocked,detached


def events(rows,clients,step):
    check([x.split("VERIFIED_")[1] for x in rows if "VERIFIED_" in x]==MARKS[step].split(),"game actions")
    check([s.split("=")[1].split()[0] for s in rows if s.startswith("LIVE module=")]==d.factory.ORDER and
          rows.count("LIVE tickHook=1")==1 and rows[-1]=="All dimensions are saved","lifecycle")
    hooks=[s for s in rows if s.startswith("LIVE activity=")]
    check(sorted(hooks)==["LIVE activity=aqu 1","LIVE activity=arq 4","LIVE activity=ddh 2"],"activity")
    players=set()
    for line in rows:
        if line.endswith(" joined the game"):
            player=line.split()[0]
            check(player not in players,"duplicate join")
            players.add(player)
        elif line.endswith(" left the game"): players.remove(line.split()[0])
        elif "VERIFIED_" in line:
            if "SURVIVAL" in line: continue
            who={d.EAST} if step else {d.WEST,d.EAST}
            check(players==who,"presence")
    check(not players,"logout")
    replies=[s[11:] for s in rows if s.startswith("LIVE reply ")]
    east=clients["east"]["replies"]
    west=clients["west"]["replies"]
    diag=inspect(replies,clients,step,rows)
    # All replies to K are literal system messages, so compare both logs in command order.
    collected=clients["cold"]["replies"] if step else west[:-4]+east+west[-4:]+clients["reconnect"]["replies"]
    check(replies[:len(collected)]==collected and len(replies)==len(collected)+1 and
          "in=2,0,2 out=2,0" in replies[-1] and "put=2,0 pick=2,0" in replies[-1],"client receipt order")
    check(not any("recipe=pause" in s for s in replies),"cancelled write")
    check("dispatch=0 split 0 4 7 1 a=1,0,1 b=0,0,0 next=-1" in east and
          "dispatch=0 split 0 4 7 1 a=1,0,1 b=1,0,1 next=-1" in east and
          "dispatch=4 collect 0 4 7 stone a=1,0,1 b=1,0,1 next=0" in east,"viewed changes")
    check("dispatch=4 collect 0 4 7 stone a=0,0,0 b=0,0,0 next=-1" in clients["cold"]["replies"] and
          "dispatch=0 split 0 4 7 1 a=0,0,0 b=0,0,0 next=0" in clients["cold"]["replies"],"cold rules")
    signal=[numbers(r) for r in rows if r.startswith("LIVE signal=")]
    check([v for t,i,v in signal if i==4]==([0] if step else [0,1,0]),"east comparator")
    check(all(i==4 or not v for t,i,v in signal),"unrelated signal")
    count,blocked,detached=waves(rows,step)
    return dict(waves=count,blocked=blocked,detached=detached,inspectNs=diag,
                eastSignals=[(t,v) for t,i,v in signal if i==4])


def verify(path=d.EXP/"runs"):
    path=Path(path)
    record=json.loads((path/"manifest.json").read_text(encoding="ascii"))
    files=lab.manifest(path)
    del files["manifest.json"]
    check(record["files"]==files and sources_match(record["sources"],d.sources()),"manifest")
    check(record["profile"]==d.ID and record["installer"]==lab.digest(d.build.RELEASE) and
          record["game"]==d.client.CLIENT and record["vanillaJson"]==d.qa.VERSION,"release")
    with ZipFile(d.build.RELEASE) as jar:
        check(record["entry"]==hashlib.sha256(jar.read("chronon-client.jar")).hexdigest(),"client library")
    check(len([k for k in record["server"] if k.startswith("mods/") and k.endswith(".jar")])==11,"mod set")
    clients=record["clients"]
    check(set(clients)=={"west","east","reconnect","cold"},"sessions")
    for where,c in clients.items():
        check(c["who"]==(d.WEST if where=="west" else d.EAST) and c["jar"]==d.client.CLIENT and
              c["loadingFrames"]>=2 and c["replies"] and c["libraries"]>1,"client")
        check(all(c[k]==clients["west"][k] for k in ("assets","libraries","version")),"profile mismatch")
    for image in ("locked","stock","east","take","placed"):
        raw=(path/(image+".png")).read_bytes()
        check(raw.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",raw[16:24])==(1280,800) and
              raw.endswith(b"IEND\xaeB\x60\x82"),"screenshot")
    check(disk(path,0)==disk(path,1),"ledger drift")
    summary={name:events((path/f"{name}.txt").read_text(encoding="ascii").splitlines(),clients,i)
             for i,name in enumerate(STATES)}
    print("Demo 11 survival and cold restart OK",summary)
    return summary


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path,nargs="?",default=d.EXP/"runs")
    verify(parser.parse_args().path)
