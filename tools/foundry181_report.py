"""Check each port against the immediately preceding observable state, including shared routes."""
from qa_pointer import sources_match
from collections import defaultdict
import gzip
import json
import re
import struct

import foundry181_runs as d
from cross61_report import old,cli,write,check
from line48_report import nbt,inventory,integer
from outlet177_report import HEADER
from record176_report import crc32c

CUTS={"play":(2,1),"resume":(2,2),"interrupted":(3,3),"recovered":(2,2)}
STARTS={"play":(0,0),"resume":(2,1),"interrupted":(2,2),"recovered":(2,2)}
MARKS={"play":["RAW","PAID","ROUTED","PRODUCT","PLACED"],"resume":["RELOADED"],
       "interrupted":["UNSEALED"],"recovered":["GENERATION"]}


def runtime(m):
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/foundry/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    return ref


def ledger(file):
    tag=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"foundry"][1]
    k,v=tag[b"ledger"]
    check(k==11 and len(v)%4==0 and len(v)>=48 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"ledger CRC")
    words=struct.unpack(">"+str(len(v)//4)+"i",v)
    magic,p,n,g,w,a,b,c,e,size=words[:10]
    check(magic==0x43480401 and p>0 and size>=0 and len(words)==11+p+3*size,"schema")
    return (p,n,g,w,(a<<32)+(b&0xffffffff),(c<<32)+(e&0xffffffff)),words[10:10+p],words[10+p:-1]


def chunk(file):
    root=nbt.compound(nbt.decode(file.read_bytes()))
    entries=root[b"block_entities"][1][1]
    by={tuple(integer(e,k) for k in (b"x",b"y",b"z")):e for e in entries}
    check(len(by)==len(entries) and integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk")
    return by


def disk(path,j):
    i,o=CUTS[j]
    h,routes,delta=ledger(path/(j+".dat"))
    check(h==(4,0,1,0,i,o) and routes==(d.LINE,1,d.LINE,3) and
          delta==((3,1,0) if i!=o else ()),"cut")
    by=chunk(path/(j+".bin"))
    for z in (2,4,10,12):
        for x in (6,8):
            expected={}
            if z==10 and x==6: expected[0]=("minecraft:cobblestone",16)
            if z==12 and x==8 and o>1: expected[0]=("minecraft:stone",o-1)
            box=by[x,-60,z]
            check(box[b"id"]==(8,b"minecraft:barrel") and inventory(box)==expected,"inventory")
        check(integer(by[9,-60,z],b"OutputSignal")==int(z==12 and o>1),"comparator")
    for pos in ((6,-59,4),(8,-61,2),(8,-61,3),(7,-61,3),(7,-61,7)):
        check(not inventory(by[pos]),"pipe contents")
    return dict(job=j,paid=i,sent=o,held=i-o,placed=1,stored=o-1)


def events(lines,j):
    check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    a,b=STARTS[j]
    check(f"input={a} output={b} pending=0 stored={a-b} " in lines[5] and
          ("mode=scan " if j=="resume" else "mode=empty ") in lines[5],"reload")
    check([line.split("VERIFIED_")[1] for line in lines if "VERIFIED_" in line]==MARKS[j],"proof order")
    moves=[]
    age=None
    ready=defaultdict(int,{3:a-b})
    pending=set()
    attempted=0
    gate=[]
    for l in lines:
        if not l.startswith("LIVE move="): continue
        tick,p,id,before,give,take,after,work=map(int,l.split("=")[1].split(","))
        if p==0:
            check(tick%8==0 and (age is None or age+8==tick),"cadence")
            for slot in pending: ready[slot]+=1
            pending.clear()
            age=tick
        check(tick==age and p==len(moves)%4 and (id in (p,d.LINE) if p in (0,2) else id==p),"order")
        check(before==ready[id]+int(id in pending) and ((give,take)==(-1,-1) or
              give in (0,1) and take in (-3,0,1)),"precondition")
        if p==1: check((give,take)==(-1,-1),"B veto")
        if give==1:
            check(ready[id]>0,"early output")
            ready[id]-=1
            b+=1
        if take==1:
            check(id not in pending,"double admission")
            pending.add(id)
            a+=1
        if give==-1 and before: gate.append((tick,p,id))
        check((after,work)==(ready[id],int(id in pending)),"postcondition")
        moves.append(dict(job=j,tick=tick,port=p,line=id,give=give,take=take,ready=after,pending=work))
    check(len(moves)>0 and len(moves)%4==0 and not pending and (a,b)==CUTS[j] and
          sum(ready.values())==a-b,"totals")
    if j=="play":
        check([(m["port"],m["line"]) for m in moves if m["take"]==1]==[(0,d.LINE),(3,3)] and
              [(m["port"],m["line"]) for m in moves if m["give"]==1]==[(2,d.LINE)] and
              any(p==0 and id==d.LINE for _,p,id in gate) and any(p==3 for _,p,id in gate),"route")
        check(lines.index("ChrononTest joined the game")<lines.index("[Server] VERIFIED_RAW")<
              lines.index("[Server] VERIFIED_PLACED")<lines.index("ChrononTest left the game"),"client")
    if j=="resume":
        tick,=[m["tick"] for m in moves if m["give"]==1 and m["port"]==3]
        check(f"LIVE signal={tick+2},3,1" in lines and gate,"comparator delay")
    return moves


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt","fault.txt"]+[j+k for j in CUTS for k in (".bin",".dat",".txt")])
    ref=runtime(m)
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.client.VERSION and m["client"]["libraries"]>0 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    check((path/"client.txt").read_text().splitlines()==["Setting user: ChrononTest",
          "Connecting to 127.0.0.1, "+str(m["port"]),"[Chronon] port=0 line=99999999 pending=0 ready=0","Stopping!"],"client")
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
