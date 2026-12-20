"""Rebuild each physical network, factory and warehouse transfer, then decode all three cuts."""
from qa_pointer import sources_match
from collections import defaultdict
from network202_report import geometry,physical,placed
import gzip
import json
import re
import struct

import depot209_runs as d
from cross61_report import old,cli,write,check
from industrial188_report import chunk,held,nbt,inventory,integer,crc32c,ZERO

SLOT=99_999_999
CUTS={"play":(1,1,1,0),"resume":(1,1,1,1),"reopen":(1,1,1,1)}
PAID=(1,1,2,1,1)
HEADER=["LIVE module="+key+" provider=example."+key.capitalize() for key in d.ORDER]+["LIVE tickHook=1"]
MARKS={"play":["UNLOADED","STILL_UNLOADED","RAW","PAID","INPUT","OUTPUT","CORE","CUT","JOIN","SATURATED","LOCKED",
               "MINED","RECLAIMED","RECONNECTED","ROUTED","PRODUCT","PLACED"],"resume":["RELOADED"],"reopen":["ONCE"]}


def ledger(file):
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    def words(name):
        kind,v=data[name]
        check(kind==11 and len(v)%4==0 and len(v)>=12 and
              crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"CRC")
        return v
    v=words(b"ledger")
    magic,count,*totals=struct.unpack(">II5Q",v[:48])
    check(magic==0x43480701 and count<=1024 and len(v)==52+32*count,"schema")
    w=words(b"docks")
    version,n=struct.unpack(">II",w[:8])
    check(version==0x43480702 and n<=1024 and len(w)==12+24*n,"layout")
    a=words(b"stock")
    code,r,s,*counts=struct.unpack(">III4Q",a[:44])
    check(code==0x43480803 and r<=1024 and s<=65536 and len(a)==48+20*(r+s),"depot schema")
    rows=tuple(struct.iter_unpack(">5i",a[44:-4]))
    return (tuple(totals),tuple(struct.iter_unpack(">6i",w[8:-4])),tuple(struct.iter_unpack(">8I",v[48:-4])),
            tuple(counts),rows[:r],rows[r:])


def rules_for(j):
    rules={0:(0,SLOT,1,0) if j=="play" else (0,SLOT,0,2),3:(0,SLOT,0,2),4:(0,SLOT,0,1)}
    return rules


def disk(path,j):
    paid,roads,entries,counts,rules,bins=ledger(path/(j+".dat"))
    check(paid==PAID and not entries and roads==(
          (0,7,-60,4,0 if j=="play" else 3,3 if j=="play" else 2),(1,7,-60,10,1,3),
          (2,7,-60,2,2,3),(3,7,-60,12,3,3),(4,19,-60,5,4,2)),"native stock")
    check(counts==CUTS[j] and rules==tuple((p,*r) for p,r in rules_for(j).items()) and
          bins==(((0,SLOT,1,0,1),) if j=="play" else ()),"depot stock")
    by=chunk(path/(j+".bin"))
    root=nbt.compound(nbt.decode((path/(j+"-east.bin")).read_bytes()))
    check(integer(root,b"xPos")==1 and integer(root,b"zPos")==0,"east chunk")
    placed(physical(nbt.compound(nbt.decode((path/(j+".bin")).read_bytes())))|physical(root))
    for box in root[b"block_entities"][1][1]:
        p=tuple(integer(box,k) for k in (b"x",b"y",b"z"))
        check(p[0]//16==1 and p not in by,"duplicate")
        by[p]=box
    for z in (2,4,10,12):
        for x in (6,8):
            box=by[x,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel")
            if z==12 and x==6:
                coal,=box[b"Items"][1][1]
                check(integer(coal,b"Slot",1)==2 and coal[b"id"]==(8,b"minecraft:coal") and
                      integer(coal,b"count")==1 and
                      integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==209,"item components")
                continue
            expected={}
            if z==10 and x==6: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if z==12 and x==8: expected=dict.fromkeys(range(27),("minecraft:dirt",1))
            if z==4 and x==8 and counts[3]: expected[0]=("minecraft:deepslate_bricks",1)
            check(inventory(box)==expected,"physical stock")
        check(integer(by[9,-60,z],b"OutputSignal")==int(z==12 or (z==4 and counts[3]>0)),"signal")
    for p,name in (((6,-59,4),"hopper"),((20,-61,5),"hopper"),((20,-61,4),"dropper"),
                   ((18,-60,5),"barrel"),((20,-60,5),"barrel")):
        check(by[p][b"id"]==(8,b"minecraft:"+name.encode()) and not inventory(by[p]),"pipe stock")
    return dict(job=j,ports=len(roads),cobble=paid[0],slate=paid[1],fuel=paid[2],
                putStone=counts[0],putSlate=counts[1],placed=counts[2],stored=counts[3],
                bins=len(bins),ledger_B=52,docks_B=12+24*len(roads),stock_B=48+20*(len(rules)+len(bins)))


def events(lines,j,tables):
    check(lines[:8]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    totals=list((0,)*5 if j=="play" else PAID)
    counts=list((0,)*4 if j=="play" else CUTS["play" if j=="resume" else "resume"])
    bin=[0,int(j=="resume")]
    check("in=%d,%d,%d out=%d,%d active=0 records=0 " % tuple(totals) in lines[8] and
          "cells=%d put=%d,%d pick=%d,%d " % (sum(bin),*counts) in lines[8] and
          ("mode=scan " if j=="resume" else "mode=empty ") in lines[8],"reload")
    check([line.split("VERIFIED_")[1] for line in lines if "VERIFIED_" in line]==MARKS[j],"proof order")
    routes={p:p for p in range(4)}
    modes={p:"both" for p in range(4)}
    states=defaultdict(lambda:list(ZERO))
    rules={}
    if j!="play":
        routes[4]=4
        modes[4]="out"
        rules=rules_for("play" if j=="resume" else "resume")
    if j=="reopen":
        routes[0]=3
        modes[0]="out"
    pending=None
    moves=[]
    waves=[]
    age=None
    wave=[]
    for row in lines:
        if pending:
            check(row==pending,"warehouse receipt")
            pending=None
            continue
        check(not row.startswith("LIVE depot="),"orphan receipt")
        if row.startswith("LIVE reply outlet="):
            match=re.fullmatch(r"LIVE reply outlet=(\d+) (store|ship) 0 99999999 (1|stone|slate) \[(\d+),(\d+),(\d+)\]",row)
            check(match and not wave,"rule")
            p,op,f,*balance=match.groups()
            check(int(p) in routes and (op=="store")== (f=="1") and
                  list(map(int,balance))==[*bin,sum(bin)],"address or contents")
            rules[int(p)]=(0,SLOT,int(op=="store"),["1","stone","slate"].index(f))
        if row.startswith("LIVE reply bank="):
            check(not wave and row=="LIVE reply bank=0 slot=99999999 stone,slate,cap=%d,%d,%d"%
                  (*bin,sum(bin)),"query")
        mode=re.match(r"LIVE reply mode=(\d+) (in|out|both)$",row)
        if mode:
            index,label=mode.groups()
            check(not wave and int(index) in routes,"mode")
            modes[int(index)]=label
        route=re.match(r"LIVE reply port=(\d+) line=(\d+) ",row)
        if route:
            p,target=map(int,route.groups())
            check(not wave and p in routes,"route")
            routes[p]=target
        if row.startswith("LIVE reply bound="):
            check(row=="LIVE reply bound=4 at=19,-60,5 line=4" and 4 not in routes and not wave,"bind")
            routes[4]=4
            modes[4]="both"
        if row.startswith("LIVE pipes="):
            tick,groups,n,probes,overflow,taken,given,veto,blocked,offline=map(int,row.split("=")[1].split(","))
            check(tick==age and len(wave)==len(routes) and not overflow,"wave")
            expected,size,joined=geometry(4 in routes,n)
            check((groups,probes)==(expected,size),"geometry")
            check((taken,given,veto,blocked,offline)==tuple(sum(int(fn(r)) for r in wave) for fn in (
                lambda r:r["take"]>0,lambda r:r["give"]>0,lambda r:r["give"]==-1,
                lambda r:r["give"]==-3,lambda r:r["give"]==-2)),"accounting")
            for r in wave:
                if r["port"]==4 and r["line"]==0 and r["reason"]!="POWER":
                    check((r["reason"]=="OPEN")==joined,"stale bridge")
                if r["port"]==3 and r["action"]=="store":
                    check((r["reason"]=="CUT")==(n==18),"west split")
                if r["port"]==0 and r["line"]==3:
                    check(r["reason"]=="OPEN" and groups==1,"wrong owner")
            waves.append(dict(job=j,tick=tick,groups=groups,copper=n,probes=probes,joined=int(joined),
                              taken=taken,given=given,veto=veto,blocked=blocked,offline=offline))
            wave=[]
        if not row.startswith("LIVE move="): continue
        payload,reason=row.split("=")[1].rsplit(",",1)
        tick,p,line,before,give,take,*after,advanced=map(int,payload.split(","))
        if not wave:
            check(tick%8==0 and (age is None or tick==age+8),"clock")
            age=tick
            changed=0
            for q in states.values():
                fuel,a,b,k,m,x,y=q
                burn=(1 if a else 2) if fuel and (a or b) else 0
                q[:]=[fuel-bool(burn),a-(burn==1),b-(burn==2),burn,k,x+(m==1),y+(m==2)]
                changed+=bool(k or m or burn)
        check(tick==age and p==len(wave) and p in routes and line==routes[p] and changed==advanced,"order")
        v=states[line]
        check(held(v)==before,"start balance")
        if p==1: check(reason=="POWER","powered input")
        if p in (0,2) or p==4 and line==4: check(reason=="OPEN","unexpected veto")
        if p==3: check(reason in ("OPEN","CUT","BARREL"),"wrong fault")
        if p==4 and line==0: check(reason in ("OPEN","POWER","CUT"),"wrong fault")
        rule=rules.get(p)
        action="direct" if rule is None else "store" if rule[2] else "ship"
        if reason=="OPEN":
            kind=0
            if modes[p]!="in":
                if action=="ship":
                    kind=1 if bin[0] and rule[3]==1 else 2 if bin[1] and rule[3]==2 else 0
                    if p==3 and kind: kind=-3  # all 27 slots contain dirt
                else:
                    kind=1 if v[5] else 2 if v[6] else 0
                    if action=="store" and kind and sum(bin)==1: kind=-3
            check(give==kind and take in ((0,) if modes[p]=="out" else (0,1,2,3)),"early output")
            if give>0:
                if action=="ship":
                    bin[give-1]-=1
                    counts[give+1]+=1
                else:
                    check(action=="store","unexpected direct output")
                    v[4+give]-=1
                    totals[2+give]+=1
                    bin[give-1]+=1
                    counts[give-1]+=1
            if take>0:
                v[take%3]+=1
                totals[take-1]+=1
        else:
            check(reason in ("POWER","CUT","BARREL") and give==take==(-1 if reason=="POWER" else -2),"veto")
        check(after==v and v[0]<=16 and held(v)-v[0]<=16,"postcondition")
        check(min(bin)>=0 and sum(bin)<=1 and [counts[k]-counts[k+2] for k in (0,1)]==bin,"stock")
        if rule:
            pending="LIVE depot="+",".join(map(str,(tick,p,*rule,*bin,sum(bin),sum(bin),*counts)))
        record=dict(job=j,tick=tick,port=p,line=line,mode=modes[p],reason=reason,give=give,take=take,coal=v[0],
                    cobble=v[1],slate=v[2],kiln=v[3],mill=v[4],bricks=v[5],slateBricks=v[6],advanced=advanced,
                    action=action,binStone=bin[0],binSlate=bin[1])
        moves.append(record)
        wave.append(record)
    check(moves and not wave and not pending and tuple(totals)==PAID and tuple(counts)==CUTS[j] and
          rules==rules_for(j) and sum(held(v) for v in states.values())==0,"end cut")
    if j=="play":
        check([(r["port"],r["take"]) for r in moves if r["take"]>0]==[(0,1),(4,3),(3,2),(3,3)] and
              [(r["port"],r["give"]) for r in moves if r["give"]>0]==[(0,1),(4,1),(3,2)] and
              {r["reason"] for r in moves if r["port"]==4 and r["binStone"]}>={"POWER","CUT"} and
              {r["give"] for r in moves if r["port"]==3 and r["action"]=="ship"}>={-2,-3} and
              any(r["give"]==-3 and r["action"]=="store" for r in moves),"route, gate and blockage")
        issue,second=[r["tick"] for r in moves if r["port"] in (3,4) and r["give"]>0]
        check(second==issue+8 and any(r["port"]==4 and r["reason"]=="OPEN" and r["binSlate"] and
              r["give"]==0 and r["mode"]=="out" for r in moves),"next wave and filter")
        transitions=[]
        for w in waves:
            if not transitions or transitions[-1]!=w["copper"]: transitions.append(w["copper"])
        check(transitions==[11,20,18,20,24,25,24,25],"split and reconnect")
        check([l for l in lines if l.startswith("LIVE reply rejected=")]==[
              "LIVE reply rejected=5 reason=CHUNK","LIVE reply rejected=4 reason=CORE",
              "LIVE reply rejected=5 reason=CONFLICT"],"refusals")
        check(lines.index("ChrononTest joined the game")<lines.index("[Server] VERIFIED_RAW")<
              lines.index("[Server] VERIFIED_PLACED")<lines.index("ChrononTest left the game"),"survival input")
    if j=="resume":
        tick,=[r["tick"] for r in moves if r["give"]==2 and r["port"]==0]
        check(f"LIVE signal={tick+2},0,1" in lines and any(r["give"]==-3 for r in moves) and
              all(r["joined"] for r in waves),"cold delay")
    if j=="reopen":
        check(all(r["give"]<=0 and r["take"]<=0 for r in moves) and
              all(r["joined"] for r in waves),"duplicate")
    tables["attempts"].extend(moves)
    tables["waves"].extend(waves)


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt"]+[j+k for j in CUTS for k in (".bin","-east.bin",".dat",".txt")])
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/depot/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.VERSION and m["client"]["libraries"]==54 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    client=(path/"client.txt").read_text().splitlines()
    play=(path/"play.txt").read_text().splitlines()
    commands=[l.replace("LIVE reply ","[Chronon] ") for l in play[:play.index("ChrononTest left the game")]
              if re.match("LIVE reply (?:port|bound|mode|outlet|bank)=",l)]
    check(client==["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(m["port"]),*commands,"Stopping!"] and
          [s.split()[1].split("=")[0] for s in commands]==["outlet","outlet","bound","port","outlet",
          "mode","mode","bank","bank","port"],"client")
    tables=defaultdict(list)
    for j in CUTS:
        tables["stock"].append(disk(path,j))
        events((path/(j+".txt")).read_text().splitlines(),j,tables)
    write(tables,out)


if __name__=="__main__":
    cli(report)
