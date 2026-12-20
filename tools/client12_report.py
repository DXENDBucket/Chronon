"""Rebuild the two-site ledger from actual port order and compare with both clients and disk."""
from qa_pointer import sources_match
import argparse
from collections import Counter,defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from zipfile import ZipFile

import client12_play as d
from client12_play import lab,check,nbt,SLOT
from power216_report import power,integer,inventory,crc32c,physical
from client11_report import numbers

STATES=("visit","cold")
CENTERS=((7,4),(7,10),(7,2),(7,12),(23,7),(519,7),(535,7))
NONE=(-1,-1,-1,-1)


def disk(path,step):
    name=STATES[step]
    file=path/(name+".dat")
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    def words(key):
        tag,raw=data[key]
        check(tag==11 and crc32c(raw[:-4])==int.from_bytes(raw[-4:],"big"),"bad "+str(key))
        return raw[:-4]
    check(struct.unpack(">II5Q",words(b"ledger"))==(0x43480701,0,3,0,3,3,0),"native payment")
    check(power(file)==((3,3,3),((0,0,0,1,0),)),"energy and recipe")
    layout=words(b"docks")
    check(struct.unpack(">II",layout[:8])==(0x43480702,7) and tuple(struct.iter_unpack(">6i",layout[8:]))==
          tuple((i,x,-60,z,i,3) for i,(x,z) in enumerate(CENTERS)),"physical ports")
    stock=words(b"stock")
    check(struct.unpack(">III4Q",stock[:44])==(0x43480A03,2,0,3,0,3,0),"native warehouse")
    check(tuple(struct.iter_unpack(">6i",stock[44:]))==((0,0,SLOT,1,0,4),(6,0,SLOT,0,1,4)),"saved rules")
    magic,who,bank,item,paid=struct.unpack(">4iq",words(b"receipt"))
    check((magic,who,bank,item)==(0x43480C01,6,4,1) and paid>0 and paid%8==0,"last receipt")
    blocks={}
    entities={}
    for x in (0,1,32,33):
        root=nbt.compound(nbt.decode((path/f"{name}-{x}.bin").read_bytes()))
        check((integer(root,b"xPos"),integer(root,b"zPos"))==(x,0),"chunk")
        blocks.update(physical(root))
        for e in root[b"block_entities"][1][1]:
            pos=tuple(integer(e,k) for k in (b"x",b"y",b"z"))
            check(pos not in entities and pos[0]//16==x,"position")
            entities[pos]=e
    def positions(block):
        return {k for k,v in blocks.items() if v==b"minecraft:"+block}
    check(positions(b"gold_block")=={(x,-60,z) for x,z in CENTERS},"seven cores")
    check(positions(b"waxed_copper_block")=={(x,-61,7) for x in range(8,24)}|
          {(7,-61,z) for z in range(2,13)}|{(x,-61,7) for x in range(519,536)},"repaired copper")
    check({(27,-60,5),(539,-60,5)}<=positions(b"stone_bricks") and
          blocks[540,-60,5]==(b"minecraft:stone_bricks" if step else b"minecraft:air"),"built products")
    for i,(x,z) in enumerate(CENTERS):
        for delta in (-1,1):
            box=entities[x+delta,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel")
            expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)} if i==1 and delta==-1 else {}
            check(inventory(box)==expected,"barrel contents")
    check(not inventory(entities[6,-59,4]) and
          all(integer(entities[x,-60,7],b"OutputSignal")==0 for x in (25,537)),"hopper and comparator")
    for label in ("west","east"):
        player=nbt.compound((path/f"{name}-{label}.nbt").read_bytes())
        check(not player[b"EnderItems"][1][1] and integer(player,b"playerGameType")==0,"survival")
        tools=[b"minecraft:iron_axe"] if label=="west" else [b"minecraft:iron_pickaxe",b"minecraft:iron_axe"]
        goods=0
        for v in player[b"Inventory"][1][1]:
            slot=integer(v,b"Slot",1)
            check(0<=slot<9 and integer(v,b"count")==1,"one stack")
            if slot<len(tools):
                check(v[b"id"]==(8,tools[slot]) and integer(v[b"components"][1],b"minecraft:damage")==1,"tool")
                tools[slot]=None
            else:
                check(inventory({b"Items":(9,(10,[v]))})=={slot:("minecraft:stone_bricks",1)},"product stack")
                goods+=1
        check(not any(tools) and goods==(label=="east" and not step),"retained product")
    return data,(who,bank,item,paid)


def signals(rows,step):
    states=defaultdict(list)
    for r in rows:
        if r.startswith("LIVE signal="):
            t,p,value=numbers(r)
            check(-1<=value<=1 and (value!=1 or p in (4,6)),"unexpected indicator")
            states[p].append((t,value))
    for p in (4,6):
        values=[value for tick,value in states[p] if value!=-1]
        check(bool(values) and values[-1]==0 and (1 in values)==(not step),"physical indicator")
    return {p:states[p] for p in (4,6)}


def profile(values):
    values=sorted(values)
    def percentile(q): return values[math.ceil(q*len(values))-1]
    return dict(n=len(values),mean=round(sum(values)/len(values),1),p50=percentile(.5),p95=percentile(.95),
                p99=percentile(.99),over50ms=sum(v>50_000_000 for v in values))


def messages(rows,clients,step):
    people=("cold-west","cold-east") if step else ("west","east","reconnect")
    received=[]
    times={}
    for label in people:
        c=clients[label]
        check(c["jar"]==d.client.CLIENT and c["who"]==(d.WEST if label.endswith("west") else d.EAST)
              and c["loadingFrames"]>=2,"client")
        reads=[s for s in c["replies"] if s.startswith("observe=")]
        check(reads and len(reads)==len(c["latencies"]),"missing response")
        last=0
        for i,(text,record) in enumerate(zip(reads,c["latencies"]),1):
            p,req,rev,ns=record
            check(req==i and rev>last and 0<ns<6_000_000_000 and rev not in times and
                  text.startswith(f"observe={p} req={req} rev={rev} "),"stale client response")
            last=rev
            times[rev]=(label,ns)
        received.extend(c["replies"])
    sent=[s[11:] for s in rows if s.startswith("LIVE reply ")]
    check(all("rejected" not in s for s in sent) and "in=3,0,3 out=3,0" in sent[-1] and
          "put=3,0 pick=3,0" in sent[-1] and Counter(sent[:-1])==Counter(received),"server and client disagree")
    return times


def observation(line,revision,times,samples,online,waiting,receipt):
    v=dict(pair.split("=") for pair in line[11:].split())
    p,rev,t,wave,seen=map(lambda k:int(v[k]),("observe","rev","tick","wave","seen"))
    check(rev==revision and rev in times and 0<=seen<=t and v["stock"]==str(sum(waiting))+",0","snapshot")
    check(tuple(int(v[k]) for k in ("winner","bank","item","paid"))==receipt,"payment history")
    check(int(v["line"])==p and v["chunk"]==str(CENTERS[p][0]//16)+",0","position")
    check(v["now"] in ("LIVE","WAIT","OFFLINE") and (v["loaded"]=="1")==(v["now"]!="OFFLINE"),"readiness")
    if wave>=0:
        check(samples.get((wave,p))==(v["state"],int(v["in"]),int(v["out"])) and 0<=t-wave<=8,"wave mismatch")
        check(v["fresh"]==("STALE" if (v["now"]=="LIVE")==(v["state"]=="CHUNK") else "KNOWN"),"history age")
        check(int(v["ready"])==(online[p] if v["now"]=="LIVE" else -1),"continuous readiness")
    else: check(v["state"]=="PENDING" and v["fresh"]!="KNOWN","pending")
    return v


def events(rows,clients,step,stored):
    times=messages(rows,clients,step)
    check([r.split("=")[1].split()[0] for r in rows if r.startswith("LIVE module=")]==d.d.factory.ORDER and
          rows.count("LIVE tickHook=1")==1 and rows[-1]=="All dimensions are saved","lifecycle")
    check(sorted(x for x in rows if x.startswith("LIVE activity="))==
          ["LIVE activity=aqu 1","LIVE activity=arq 4","LIVE activity=ddh 2"],"activity hooks")
    pset=set(range(7 if step else 5))
    rules={0,6} if step else set()
    waiting=[0,0]
    receipt=stored if step else NONE
    transfers=[]
    count=rev=0
    last=phase=None
    samples={}
    online=defaultdict(lambda:-1)
    moves={}
    branches={}
    observed=defaultdict(list)
    callers=defaultdict(list)
    idle=defaultdict(int)
    costs=[]
    relays=[]
    flow=[]
    marks=[]
    fuel=raw=delivered=burned=kiln=mill=step*3
    charge=0
    conditions=Counter()
    players=set()
    for line in rows:
        if line.endswith(" joined the game"): players.add(line.split()[0])
        if line.endswith(" left the game"): players.remove(line.split()[0])
        if line.startswith("[Server] VERIFIED_"):
            m=line.split("VERIFIED_")[1]
            marks.append(m)
            if m in ("QUIET","SINGLE","PAIRED"):
                check(phase is None,"nested phases")
                phase=m
            elif m.endswith("_END"):
                check(m==phase+"_END","unpaired phase")
                phase=None
            if m in ("WEST_WON","PAIRED","REMOTE_READY","EAST_PAID","SECOND"):
                check(players=={d.WEST,d.EAST},"two real players required")
            if m=="DISCONNECTED": check(players=={d.WEST},"disconnect")
        if line.startswith("LIVE reply bound="): pset.add(int(line.split("=")[1][0]))
        if line.startswith("LIVE reply dispatch=") and not line.endswith(" off"):
            p=int(line.split("=")[1][0])
            check(line.startswith("LIVE reply "+(d.SPLIT if p==0 else f"dispatch={p} "+d.COLLECT)),"rule")
            rules.add(p)
        if line=="LIVE reply outlet=4 direct": rules.remove(4)
        if line.startswith("LIVE reply observe="):
            rev+=1
            v=observation(line,rev,times,samples,online,waiting,receipt)
            label,ns=times[rev]
            costs.append((int(v["ns"]),ns))
            observed[int(v["observe"])].append(v)
            if phase:
                check(v["observe"]=="6" and v["now"]=="OFFLINE" and v["state"]=="CHUNK" and
                      v["sim"]==v["sync"]=="0" and v["stock"]=="2,0" and v["loaded"]=="0","observer interference")
                callers[phase].append((label,int(v["ns"]),ns))
        if line.startswith("LIVE burn="):
            t,p,left,battery=numbers(line)
            burned+=1
            charge+=4
            check((p,left,battery)==(0,fuel-burned,charge),"fuel debit")
        if line.startswith("LIVE motor="):
            t,p,finished,cut,recipe,smelt,*q=numbers(line)
            check(p==0 and cut in (-1,0) and smelt in (-1,0) and recipe in (0,1),"motor")
            mill+=cut==0
            kiln+=smelt==0
            charge-=(cut==0)+3*(smelt==0)
            check(charge>=0 and sum(q)==fuel-burned+raw-delivered,"motor balance")
        if line.startswith("LIVE power="):
            t,checks,*summary=numbers(line)
            check(summary==[burned,kiln,mill,charge],"charge")
        if line.startswith("LIVE relay="): relays.append(numbers(line))
        if line.startswith("LIVE dispatch="):
            t,p,a,b,slot,cap,f,u,v,target,out,*balance=numbers(line)
            check(p in rules and p not in branches and (a,b,slot)==(0,4,SLOT) and
                  (cap,f)==((1,0) if not p else (0,1)),"active route")
            score=tuple((1 if n else -1) if p else (-1 if n else 0) for n in waiting)
            expect=0 if score[0]>=0 else 4 if score[1]>=0 else -1
            check((u,v)==score and target==expect and out in ((0,) if target<0 else (-3,1) if p else (0,1)),
                  "intermediate choice")
            if out==1:
                waiting[target//4]+= -1 if p else 1
                transfers.append((t,p,target))
                if p:
                    check(relays and relays.pop(0)==(t,p,target,1,sum(waiting),0),"single commit")
                    receipt=p,target,1,t
            check(balance==[waiting[0],0,waiting[0],waiting[1],0,waiting[1]],"intermediate stock")
            branches[p]=(t,out)

        if line.startswith("LIVE move="):
            body,state=line.split("=")[1].rsplit(",",1)
            t,p,owner,before,out,received,*q=map(int,body.split(","))
            check(p==owner==len(moves) and state in ("OPEN","POWER","CHUNK","BARREL","TARGET","CUT"),"port order")
            samples[t,p]=(state,received,out)
            if state=="CHUNK": online[p]=-1
            elif online[p]<0: online[p]=t
            moves[p]=(t,state,out)
            conditions[p,state,out]+=1
            if state=="POWER": check(out==received==-1,"redstone")
            if state not in ("OPEN","POWER"): check(out==received==-2,"offline")
            if p in rules and state=="OPEN":
                check(branches.pop(p,None)==(t,out),"missing attempt")
            else: check(out<=0 and p not in branches,"unpermitted dispatch")
            if p==0:
                check(before==fuel-burned+raw-delivered,"before transfer")
                fuel+=received==3
                raw+=received==1
                if received>0: flow.append(received)
                delivered+=out==1
                check(min(q)>=0 and q[0]==fuel-burned and sum(q[1:7])==raw-delivered,"line balance")
            else: check(before==0 and not any(q[:7]) and received<=0,"inactive line")
        if line.startswith("LIVE pipes="):
            t=numbers(line)[0]
            check(t%8==0 and (last is None or t==last+8) and set(moves)==pset and
                  all(tick==t for tick,state,out in moves.values()) and not branches and not relays,"wave gap")
            if phase:
                check(moves[6][1]=="CHUNK" and moves[5][1]=="CHUNK" and waiting==[1,1],"observation changed result")
                idle[phase]+=1
            if moves.get(4)==(t,"OPEN",1):
                check(moves.get(6)==(t,"OPEN",0) and 6 in rules and transfers[-2:]==[(t,0,0),(t,4,0)] and
                      waiting==[0,0],"contention")
            if moves.get(6)==(t,"OPEN",1):
                check(all(moves[i][1]=="CHUNK" for i in range(5)),"remote delivery woke origin")
            count+=1
            last=t
            moves.clear()
    check(not players and not moves and not branches and not relays and rev==len(times),"partial trace")
    check(receipt==stored and (fuel,burned,raw,kiln,mill,delivered,charge)==(3,3,3,3,3,3,0) and
          waiting==[0,0] and rules=={0,6},"final ledger")
    check([entry[1:] for entry in transfers]==([] if step else [(0,0),(4,0),(0,0),(0,4),(6,0),(6,4)])
          and flow==([] if step else [3,1,3,3,1,1]),"payment flow")
    signal=signals(rows,step)
    if not step:
        for i in (1,4):
            t,p,_=transfers[i]
            check((t+2,1) in signal[p],"comparator microtiming")
    result=dict(waves=count,transfers=transfers,receipt=receipt,signals=signal,
                responses=rev,firstNs=costs[0],readNs=profile([x[0] for x in costs]),
                clientNs=profile([x[1] for x in costs]),
                repeatReadNs=profile([x[0] for x in costs[1:]]),
                repeatClientNs=profile([x[1] for x in costs[1:]]))
    expected=("SURVIVAL_CHRONONTEST SURVIVAL_CHRONONTWO WEST_COLD EAST_COLD SECOND_AIR SECOND" if step else
              "SURVIVAL_CHRONONTEST SURVIVAL_CHRONONTWO TOGETHER HOME_READY ARRIVE_REQUEST ARRIVE_ACCEPT EAST_READY "
              "KIT BOUND CUT COPPER WIRED FUEL1 RAW1 HELD WEST_WON WEST_TAKE WEST_GOT WEST_REBUILT_AIR WEST_REBUILT "
              "WEST_BRICK_AIR WEST_BRICK FUEL2 RAW2 BOTH_PAID FULL NETHER_REQUEST NETHER_ACCEPT GONE QUIET QUIET_END "
              "SINGLE SINGLE_END PAIRED PAIRED_END ASLEEP RETURN_REQUEST RETURN_ACCEPT REMOTE_READY VISIT_REQUEST "
              "VISIT_ACCEPT WEST_GONE DUMMY_0 DUMMY_9 DUMMY_18 UNTOUCHED EAST_PAID EAST_TAKE EAST_GOT EAST_REBUILT_AIR "
              "EAST_REBUILT EAST_BRICK_AIR EAST_BRICK WEST_BACK_REQUEST WEST_BACK_ACCEPT WEST_PROOF DISCONNECTED "
              "SURVIVAL_CHRONONTWO RECONNECTED")
    check(marks==expected.split(),"harness markers")
    if not step:
        check(all(conditions[k] for k in [(6,"POWER",-1),(6,"OPEN",-3),(6,"CUT",-2),(6,"CHUNK",-2),
             (0,"POWER",-1),(0,"CHUNK",-2),(6,"BARREL",-2),(4,"BARREL",-2)]),"missing obstacle")
        check(any(x["winner"]=="4" for x in observed[6]) and any(x["winner"]=="6" for x in observed[6]) and
              any(x["out"]=="-3" for x in observed[6]) and any(x["state"]=="CUT" for x in observed[6]) and
              any(x["now"]=="OFFLINE" for x in observed[0]),"unseen transition")
        check(set(idle)=={"QUIET","SINGLE","PAIRED"} and all(n>0 for n in idle.values()) and
              not callers["QUIET"] and Counter(x[0] for x in callers["SINGLE"])=={"west":10} and
              Counter(x[0] for x in callers["PAIRED"])=={"west":10,"east":10},"read treatments")
        result.update(offlineWaves=dict(idle),full=conditions[6,"OPEN",-3],
                      stale=[{k:v[k] for k in ("rev","tick","wave","state","now","ready","sim")}
                             for v in observed[6] if v["fresh"]=="STALE"],
                      contentionTick=transfers[1][0],cut=conditions[6,"CUT",-2],
                      readPhases={k:dict(server=profile([x[1] for x in group]),client=profile([x[2] for x in group]))
                                  for k,group in callers.items() if group})
    return result


def timing(rows,step):
    """The harness is not the clock. Keep both command brackets and the real packet/level callbacks."""
    markers={}
    phases=defaultdict(list)
    tickets=defaultdict(list)
    last=None
    waiting=[]
    handlers=[]
    for i,line in enumerate(rows):
        if line.startswith("The time is "):
            tick=int(line.split()[-1])
            for m in waiting: markers[m]=(last,tick)
            last=tick
            waiting.clear()
        if line.startswith("[Server] VERIFIED_"):
            waiting.append(line.split("VERIFIED_")[1])
        if line.startswith("LIVE handler="): handlers.append(int(line.split("=")[1]))
        if line.startswith("LIVE playerTicket="):
            tick,p,op,name=line.partition("=")[2].split(",",3)
            check("player" in name and op in ("add","remove"),"player ticket")
            tickets[int(p),op].append(int(tick))
        if line.startswith("LIVE site="):
            tick,p,event,who=line.split("=")[1].split(",")
            check(event in ("simulate","unload","send","readyToSend") and
                  (who in (d.WEST,d.EAST) if event=="send" else who=="-"),"attribution")
            phases[int(p),event,who].append(int(tick))
    check(len(handlers)==sum(r.startswith("LIVE reply observe=") for r in rows),"handler timing")
    check(markers and not waiting and all(a is not None and a<=b for a,b in markers.values()),"command brackets")
    check(all(phases[p,"simulate","-"] and phases[p,"send",w] for p,w in
              ((0,d.WEST),(1,d.WEST),(32,d.EAST),(33,d.EAST))),"initial visibility")
    for row in rows:
        if not row.startswith("LIVE reply observe="): continue
        o=dict(pair.split("=") for pair in row[11:].split())
        p=int(o["chunk"].split(",")[0])
        t=int(o["seen"])
        check((o["sim"]=="1")==(t in phases[p,"simulate","-"]) and
              (o["sync"]=="1")==any(t in phases[p,"send",who] for who in (d.WEST,d.EAST)),"wrong activity frame")
    result=dict(firstHandlerNs=handlers[0],handlerNs=profile(handlers),repeatHandlerNs=profile(handlers[1:]),arrival={},
                unload={p:phases[p,"unload","-"] for p in (0,1,32,33)})
    if not step:
        for name,player,p,stop in (("ARRIVE",d.EAST,33,"NETHER_REQUEST"),
                                   ("RETURN",d.EAST,33,"VISIT_REQUEST"),
                                   ("VISIT",d.WEST,32,"WEST_BACK_REQUEST"),
                                   ("WEST_BACK",d.WEST,0,"DISCONNECTED")):
            request=markers[name+"_REQUEST"][0]
            accepted=markers[name+"_ACCEPT"]
            end=markers[stop][0]
            a=rows.index("[Server] VERIFIED_"+name+"_REQUEST")
            b=rows.index("[Server] VERIFIED_"+name+"_ACCEPT")
            line,=[i for i in range(a,b) if rows[i].startswith("Teleported "+player+" to ")]
            bracket=tuple(int(r.split()[-1]) for r in (next(v for v in reversed(rows[:line]) if v.startswith("The time is ")),
                                                      next(v for v in rows[line:] if v.startswith("The time is "))))
            check(request<=bracket[0]<=bracket[1]<=accepted[0]<end,"teleport order")
            def first(series):
                return next((tick for tick in series if bracket[0]<=tick<end),None)
            result["arrival"][name]=dict(request=request,teleport=bracket,accepted=accepted,
                   activeBefore=bracket[0]-1 in phases[p,"simulate","-"],
                   ticket=first(tickets[p,"add"]),send=first(phases[p,"send",player]),
                   simulate=first(phases[p,"simulate","-"]),readyToSend=first(phases[p,"readyToSend","-"]))
            check(result["arrival"][name]["send"] is not None,"no visibility on arrival")
        for begin,end,targets in (("NETHER_REQUEST","RETURN_REQUEST",(32,33)),("VISIT_REQUEST","WEST_BACK_REQUEST",(0,1))):
            a,b=markers[begin][0],markers[end][1]
            for p in targets:
                check(any(a<=t<=b for t in phases[p,"unload","-"]),"missing physical unload")
        a,b=markers["QUIET"][0],markers["ASLEEP"][1]
        for p in (32,33):
            check(not any(a<=t<=b for t in phases[p,"simulate","-"]+tickets[p,"add"]+
                          phases[p,"send",d.WEST]+phases[p,"send",d.EAST]),"remote read reactivated a chunk")
    return result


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
    check(set(clients)=={"west","east","reconnect","cold-west","cold-east"},"sessions")
    for c in clients.values():
        check(all(c[k]==clients["west"][k] for k in ("assets","libraries","version")),"profile mismatch")
    for image in ("west-barrel","east-barrel","offline","delivered","built"):
        raw=(path/(image+".png")).read_bytes()
        check(raw.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",raw[16:24])==(1280,800) and
              raw.endswith(b"IEND\xaeB\x60\x82"),"screenshot")
    data,receipt=disk(path,0)
    check((data,receipt)==disk(path,1),"ledger drift")
    summary={}
    for i,name in enumerate(STATES):
        rows=(path/f"{name}.txt").read_text(encoding="ascii").splitlines()
        summary[name]=events(rows,clients,i,receipt)|timing(rows,i)
    print("Demo 12 two-site survival and cold restart OK",json.dumps(summary))
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path,nargs="?",default=d.EXP/"runs")
    verify(parser.parse_args().path)
