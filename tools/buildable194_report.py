"""Replay every enrolled endpoint and all thermally active lines from archived vanilla evidence."""
from qa_pointer import sources_match
from collections import defaultdict
import gzip
import json
import re
import struct

import buildable194_runs as d
from cross61_report import old,cli,write,check
from industrial188_report import chunk,held,nbt,inventory,integer,crc32c,HEADER,ZERO

CUTS={"play":(1,1,2,1,0),"resume":(1,1,2,1,1)}
MARKS={"play":["UNLOADED","STILL_UNLOADED","RAW","PAID","INPUT","OUTPUT","CORE","LOCKED",
               "MINED","RECOVERED_CORE","REBUILT","ROUTED","PRODUCT","PLACED"],"resume":["RELOADED"]}


def ledger(file):
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"buildable"][1]
    def words(name):
        kind,v=data[name]
        check(kind==11 and len(v)%4==0 and len(v)>=12 and
              crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"CRC")
        return v
    v=words(b"ledger")
    magic,count,*totals=struct.unpack(">II5Q",v[:48])
    check(magic==0x43480601 and len(v)==52+32*count,"schema")
    w=words(b"docks")
    version,n=struct.unpack(">II",w[:8])
    check(version==0x43480602 and n<=64 and len(w)==12+20*n,"layout")
    return tuple(totals),tuple(struct.iter_unpack(">5i",w[8:-4])),tuple(struct.iter_unpack(">8I",v[48:-4]))


def disk(path,j):
    paid,roads,entries=ledger(path/(j+".dat"))
    check(paid==CUTS[j] and roads==((0,7,-60,4,d.LINE if j=="play" else 3),(1,7,-60,10,1),
          (2,7,-60,2,2),(3,7,-60,12,3),(4,3,-60,5,d.LINE)) and
          entries==(((3,0,0,0,0,0,0,1),) if j=="play" else ()),"native stock")
    by=chunk(path/(j+".bin"))
    for z in (2,4,10,12):
        for x in (6,8):
            box=by[x,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel"),"barrel")
            if z==12 and x==6:
                coal,=box[b"Items"][1][1]
                check(integer(coal,b"Slot",1)==2 and coal[b"id"]==(8,b"minecraft:coal") and
                      integer(coal,b"count")==1 and
                      integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==194,"item components")
                continue
            expected={}
            if z==10 and x==6: expected={0:("minecraft:cobblestone",16),1:("minecraft:coal",16)}
            if z==12 and x==8: expected=dict.fromkeys(range(27),("minecraft:dirt",1))
            if z==4 and x==8 and paid[4]: expected[0]=("minecraft:deepslate_bricks",1)
            check(inventory(box)==expected,"physical stock")
        check(integer(by[9,-60,z],b"OutputSignal")==int(z==12 or (z==4 and paid[4]>0)),"signal")
    for p in ((6,-59,4),(4,-61,5),(4,-61,4),(7,-61,7),(2,-60,5),(4,-60,5)):
        check(not inventory(by[p]),"pipe stock")
    return dict(job=j,ports=len(roads),cobble=paid[0],slate=paid[1],coal=paid[2],placed=paid[3],stored=paid[4],
                held=len(entries),ledger_B=52+32*len(entries),docks_B=12+20*len(roads))


def events(lines,j):
    check(lines[:6]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    totals=list((0,)*5 if j=="play" else CUTS["play"])
    check(("in=%d,%d,%d out=%d,%d active=0 records=" % tuple(totals))+str(int(j=="resume"))+" " in lines[6]
          and ("mode=scan " if j=="resume" else "mode=empty ") in lines[6],"reload")
    check([line.split("VERIFIED_")[1] for line in lines if "VERIFIED_" in line]==MARKS[j],"proof order")
    routes={p:p for p in range(4)}
    states=defaultdict(lambda:list(ZERO))
    if j=="resume":
        routes.update({0:d.LINE,4:d.LINE})
        states[3][6]=1
    moves=[]
    age=None
    remaining=[]
    for row in lines:
        route=re.match(r"LIVE reply port=(\d+) line=(\d+) ",row)
        if route:
            p,target=map(int,route.groups())
            check(not remaining and p in routes,"route")
            routes[p]=target
        if row.startswith("LIVE reply bound="):
            check(row=="LIVE reply bound=4 at=3,-60,5 line=4" and 4 not in routes and not remaining,"bind")
            routes[4]=4
        if row.startswith("LIVE reply unbound="):
            check(row=="LIVE reply unbound=4 retained=99999999" and routes.pop(4)==d.LINE and not remaining,"detach")
        if not row.startswith("LIVE move="): continue
        payload,reason=row.split("=")[1].rsplit(",",1)
        tick,p,line,before,give,take,*after,advanced=map(int,payload.split(","))
        if not remaining:
            check(tick%8==0 and (age is None or tick==age+8),"clock")
            age=tick
            remaining=sorted(routes,reverse=True)
            changed=0
            # Unlike the game, scan all accessed lines even when detached or waiting.
            for q in states.values():
                fuel,a,b,k,m,x,y=q
                burn=(1 if a else 2) if fuel and (a or b) else 0
                q[:]=[fuel-bool(burn),a-(burn==1),b-(burn==2),burn,k,x+(m==1),y+(m==2)]
                changed+=bool(k or m or burn)
        check(tick==age and p==remaining.pop() and line==routes[p] and changed==advanced,"port order")
        v=states[line]
        check(held(v)==before,"start balance")
        if p==1: check(reason=="POWER","powered input")
        if reason=="OPEN":
            kind=1 if v[5] else 2 if v[6] else 0
            check((give==kind or (kind and give==-3 and p==3)) and take in (0,1,2,3),"early output")
            if give>0:
                v[4+give]-=1
                totals[2+give]+=1
            if take>0:
                v[take%3]+=1
                totals[take-1]+=1
        else:
            check(reason in ("POWER","CORE","BARREL") and give==take==(-1 if reason=="POWER" else -2),"veto")
        check(after==v and v[0]<=16 and held(v)-v[0]<=16,"postcondition")
        moves.append(dict(job=j,tick=tick,port=p,line=line,reason=reason,give=give,take=take,coal=v[0],
                          cobble=v[1],slate=v[2],kiln=v[3],mill=v[4],bricks=v[5],slateBricks=v[6],advanced=advanced))
    check(moves and not remaining and tuple(totals)==CUTS[j] and
          sum(held(v) for v in states.values())==int(j=="play"),"end cut")
    if j=="play":
        check([(r["port"],r["take"]) for r in moves if r["take"]>0]==[(0,1),(4,3),(3,2),(3,3)] and
              [(r["port"],r["give"]) for r in moves if r["give"]>0]==[(4,1)] and
              {r["reason"] for r in moves if r["port"]==4 and r["bricks"]}>={"POWER","CORE"} and
              {r["give"] for r in moves if r["port"]==3}>={-2,-3},"route, gate and blockage")
        check([l for l in lines if l.startswith("LIVE reply rejected=")]==[
              "LIVE reply rejected=5 reason=CHUNK","LIVE reply rejected=4 reason=CORE",
              "LIVE reply rejected=5 reason=CONFLICT"],"refusals")
        check(lines.index("ChrononTest joined the game")<lines.index("[Server] VERIFIED_RAW")<
              lines.index("[Server] VERIFIED_PLACED")<lines.index("ChrononTest left the game"),"survival input")
    if j=="resume":
        tick,=[r["tick"] for r in moves if r["give"]==2 and r["port"]==0]
        check(f"LIVE signal={tick+2},0,1" in lines and any(r["give"]==-3 for r in moves),"cold delay")
    return moves


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt"]+[j+k for j in CUTS for k in (".bin",".dat",".txt")])
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/buildable/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.VERSION and m["client"]["libraries"]==54 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    client=(path/"client.txt").read_text().splitlines()
    play=(path/"play.txt").read_text().splitlines()
    commands=[l.replace("LIVE reply ","[Chronon] ") for l in play
              if re.match("LIVE reply (?:port|bound|unbound)=",l)]
    check(client==["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(m["port"]),*commands,"Stopping!"] and
          [s.split()[1].split("=")[0] for s in commands]==["port","bound","port","unbound","bound","port"],"client")
    tables=defaultdict(list)
    for j in CUTS:
        tables["stock"].append(disk(path,j))
        tables["attempts"].extend(events((path/(j+".txt")).read_text().splitlines(),j))
    write(tables,out)


if __name__=="__main__":
    cli(report)
