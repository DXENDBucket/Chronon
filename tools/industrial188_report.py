"""Reconstruct each wave from physical transfers, then inspect barrels and the independent ledger."""
from qa_pointer import sources_match
from collections import defaultdict
import gzip
import json
import re
import struct

import industrial188_runs as d
from cross61_report import old,cli,write,check
from line48_report import nbt,inventory,integer
from foundry181_report import chunk
from record176_report import crc32c

# cobblestone, slate, coal, stone brick, slate brick
CUTS={"play":(1,1,2,1,0),"resume":(1,1,2,1,1),"interrupted":(1,2,3,1,2),"recovered":(1,1,2,1,1)}
BEFORE={"play":(0,0,0,0,0),"resume":CUTS["play"],"interrupted":CUTS["resume"],"recovered":CUTS["resume"]}
HEADER=["LIVE module="+name+" provider=example."+name.capitalize() for name in
        ("kiln","mill","breaker","panel","outlet")]+["LIVE tickHook=1"]
ZERO=(0,)*7
MARKS={"play":["RAW","PAID","ROUTED","PRODUCT","PLACED"],"resume":["RELOADED","SECOND_GATE"],
       "interrupted":["UNSEALED"],"recovered":["GENERATION"]}


def ledger(file):
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"industrial"][1]
    k,v=data[b"ledger"]
    check(k==11 and len(v)%4==0 and len(v)>=68 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"CRC")
    magic,count,*totals=struct.unpack(">II5Q",v[:48])
    check(magic==0x43480501 and len(v)==68+32*count,"schema")
    routes=struct.unpack(">4I",v[48:64])
    entries=tuple(struct.iter_unpack(">8I",v[64:-4]))
    return tuple(totals),routes,entries


def disk(path,j):
    paid,roads,entries=ledger(path/(j+".dat"))
    check(paid==CUTS[j] and roads==((d.LINE if j=="play" else 3),1,d.LINE,3) and
          entries==(((3,0,0,0,0,0,0,1),) if j=="play" else ()),"native stock")
    by=chunk(path/(j+".bin"))
    for z in (2,4,10,12):
        for x in (6,8):
            expected={}
            if z==10 and x==6: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if z==12 and x==8: expected=dict.fromkeys(range(27),("minecraft:dirt",1))
            if z==4 and x==8 and paid[4]: expected[0]=("minecraft:deepslate_bricks",paid[4])
            box=by[x,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel") and inventory(box)==expected,"physical stock")
        check(integer(by[9,-60,z],b"OutputSignal")==int(z==12 or (z==4 and paid[4]>0)),"signal")
    for p in ((6,-59,4),(8,-61,2),(8,-61,3),(7,-61,3),(7,-61,7)):
        check(not inventory(by[p]),"pipe stock")
    return dict(job=j,cobble=paid[0],slate=paid[1],coal=paid[2],placed=paid[3],stored=paid[4],held=len(entries))


def held(v):
    # The two machine slots hold material IDs, not counts.
    return v[0]+v[1]+v[2]+bool(v[3])+bool(v[4])+v[5]+v[6]


def events(lines,j):
    check(lines[:6]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    totals=list(BEFORE[j])
    check(("in=%d,%d,%d out=%d,%d active=0 records=" % tuple(totals))+str(int(j=="resume"))+" " in lines[6]
          and ("mode=scan " if j=="resume" else "mode=empty ") in lines[6],"reload")
    check([line.split("VERIFIED_")[1] for line in lines if "VERIFIED_" in line]==MARKS[j],"proof order")
    routes=[0,1,2,3] if j=="play" else [d.LINE if j=="resume" else 3,1,d.LINE,3]
    states=defaultdict(lambda:list(ZERO))
    if j=="resume": states[3][6]=1
    moves=[]
    age=None
    for row in lines:
        route=re.match(r"LIVE reply port=(\d+) line=(\d+) ",row)
        if route:
            p,target=map(int,route.groups())
            routes[p]=target
        if not row.startswith("LIVE move="): continue
        tick,p,line,before,give,take,*after,advanced=map(int,row.split("=")[1].split(","))
        if p==0:
            check(tick%8==0 and (age is None or tick==age+8),"clock")
            age=tick
            changed=0
            # Full scan oracle. Observe all previously accessed lines, including detached ones.
            for q in states.values():
                fuel,a,b,k,m,x,y=q
                burn=(1 if a else 2) if fuel and (a or b) else 0
                q[:]=[fuel-bool(burn),a-(burn==1),b-(burn==2),burn,k,x+(m==1),y+(m==2)]
                changed+=bool(k or m or burn)
        check(tick==age and p==len(moves)%4 and line==routes[p] and changed==advanced,"port order")
        v=states[line]
        check(held(v)==before and ((give,take)==(-1,-1) or
              give in (-3,-2,0,1,2) and take in (0,1,2,3)),"attempt")
        if p==1: check((give,take)==(-1,-1),"powered input")
        if give!=-1:
            kind=1 if v[5] else 2 if v[6] else 0
            check(give==kind or (kind and give in (-2,-3)),"early output")
            if give>0:
                v[4+give]-=1
                totals[2+give]+=1
            if take>0:
                v[take%3]+=1
                totals[take-1]+=1
        check(after==v and v[0]<=16 and held(v)-v[0]<=16,"postcondition")
        moves.append(dict(job=j,tick=tick,port=p,line=line,give=give,take=take,coal=v[0],cobble=v[1],slate=v[2],
                          kiln=v[3],mill=v[4],bricks=v[5],slateBricks=v[6],advanced=advanced))
    check(moves and len(moves)%4==0 and tuple(totals)==CUTS[j] and
          sum(held(v) for v in states.values())==int(j=="play"),"end cut")
    if j=="play":
        check([(r["port"],r["take"]) for r in moves if r["take"]>0]==[(0,1),(2,3),(3,2),(3,3)] and
              [(r["port"],r["give"]) for r in moves if r["give"]>0]==[(2,1)] and
              any(r["port"]==0 and r["bricks"] and r["give"]==-1 for r in moves) and
              {r["give"] for r in moves if r["port"]==3}>={-2,-3},"route, gate and blockage")
        check(lines.index("ChrononTest joined the game")<lines.index("[Server] VERIFIED_RAW")<
              lines.index("[Server] VERIFIED_PLACED")<lines.index("ChrononTest left the game"),"survival input")
    if j=="resume":
        tick,=[r["tick"] for r in moves if r["give"]==2 and r["port"]==0]
        check(f"LIVE signal={tick+2},0,1" in lines and any(r["give"]==-3 for r in moves),"cold delay")
        check(any(r["port"]==0 and r["line"]==3 and r["give"]==-1 and r["slateBricks"]==1 and
                  r["tick"]<tick for r in moves),"second power source")
    return moves


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt","fault.txt"]+[j+k for j in CUTS for k in (".bin",".dat",".txt")])
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/industrial/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.VERSION and m["client"]["libraries"]==54 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    check((path/"client.txt").read_text().splitlines()==["Setting user: ChrononTest",
          "Connecting to 127.0.0.1, "+str(m["port"]),"[Chronon] port=0 line=99999999 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=0,0,0,0,0,0,0","Stopping!"],"client")
    check((path/"fault.txt").read_text().splitlines()==["unclean shutdown","mixed or changed generation",
          "all files matched including playerdata"],"generation")
    tables=defaultdict(list)
    for j in CUTS:
        tables["stock"].append(disk(path,j))
        tables["attempts"].extend(events((path/(j+".txt")).read_text().splitlines(),j))
    check(ledger(path/"resume.dat")==ledger(path/"recovered.dat"),"ledger restore")
    write(tables,out)


if __name__=="__main__":
    cli(report)
