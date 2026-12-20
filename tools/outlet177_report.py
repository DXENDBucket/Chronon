"""Check the survival loop independently against native and vanilla disk records."""
from qa_pointer import sources_match
from collections import defaultdict
import gzip
import json
import re
import struct

import outlet177_runs as d
from cross61_report import old,cli,write,check
from line48_report import integer,inventory,nbt
from play172_report import stock,HEADER as OLD

HEADER=OLD[:-1]+["LIVE module=outlet provider=example.Outlet",OLD[-1]]
MARKS="POWER OPEN OPEN_DRAIN CLOSED TAKE RETURN TAKE_AGAIN PLACED SPENT DOWNSTREAM EMPTY_HOPPER".split()
N=1000000
MID=155648


def array_hash(words):
    h=1
    for val in words: h=(31*h+val)&0xffffffff
    return h if h<2**31 else h-2**32


def decode(file):
    tag=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"workshop"][1]
    check(integer(tag,b"retired",4)==0,"retired items")
    def words(name):
        k,v=tag[name]
        check(k==11 and len(v)%4==0,"codec")
        return struct.unpack(">"+str(len(v)//4)+"i",v)
    h,cold,mask=map(words,(b"head",b"other",b"mask"))
    check(len(h)==11 and h[:3]==(0x43483301,N,2) and len(cold)%3==0 and
          h[-2:]==(array_hash(cold),array_hash(mask)),"header")
    return h,cold,mask


def disk(folder,j):
    h,cold,mask=decode(folder/(j+".dat"))
    t,selected,delay,sent,made,total=h[3:9]
    play=j=="play"
    check(not mask and len(cold)==3 and [selected,cold[0]]==([MID,0] if play else [0,MID]),"selection")
    cards={selected:(delay,sent),cold[0]:cold[1:]}
    check([cards[i][1] for i in (0,MID)]==[4 if play else 5,4] and sent+cold[2]==total,"withdrawals")
    check(0<t<1033 and all(0<=v<=t and 0<=s<=stock(t-v)[4] for v,s in cards.values()),"ages")
    check(stock(t)[4]*(N-2)+sum(stock(t-v)[4] for v,s in cards.values())==made,"production mass")
    root=nbt.compound(nbt.decode((folder/(j+".bin")).read_bytes()))
    blocks=root[b"block_entities"][1][1]
    by={tuple(integer(e,i) for i in (b"x",b"y",b"z")):e for e in blocks}
    check(len(by)==len(blocks) and integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk")
    def container(x,y,z,kind,*items):
        tag=by[x,y,z]
        check(tag[b"id"]==(8,("minecraft:"+kind).encode()) and
              inventory(tag)=={i:("minecraft:"+name,q) for i,(name,q) in enumerate(items)},"inventory")
        return sum(q for i,(name,q) in inventory(tag).items() if name=="minecraft:stone")
    dropper=container(7,-61,7,"dropper",("stone",3))
    stored=container(9,-61,7,"barrel",("stone",3))
    outlet=container(8,-60,7,"barrel",("dirt",3),("stone",1 if play else 2))
    container(7,-61,6,"hopper")
    container(6,-60,10,"barrel",("cobblestone",16))
    for z in (4,10): container(8,-60,z,"barrel")
    check(integer(by[9,-60,7],b"OutputSignal")==1,"outlet comparator")
    check(total==1+dropper+stored+outlet,"placed plus physical stock")
    return dict(job=j,time=t,first=t-cards[0][0],middle=t-cards[MID][0],made=made,sent=total,
                dropper=dropper,stored=stored,outlet=outlet,placed=1,unclaimed=made-total)


def events(lines,j):
    play=j=="play"
    check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    markers=[l for l in lines if "VERIFIED_" in l]
    check(markers==["[Server] VERIFIED_"+v for v in (MARKS if play else ["RESTORED"])],"proof sequence")
    if play:
        check(lines.index("ChrononTest joined the game")<lines.index(markers[0])<lines.index(markers[-1])<
              lines.index("ChrononTest left the game") and "LIVE reply Active batch retained" in lines,"player")
    prev=0 if play else 8
    ports=[]
    signals=[]
    b=[]
    pending=None
    last=(-1,-1)
    for line in lines:
        if line.startswith("LIVE signal="):
            signals.append(tuple(map(int,line.split("=")[1].split(","))))
        if line.startswith("LIVE event="):
            tick,index,kind,before,after=line.split("=")[1].split(",")
            tick,index,before,after=map(int,(tick,index,before,after))
            check(last<(tick,index) and tick%8==0 and pending is None,"event order")
            last=(tick,index)
            if index==1:
                check((kind,before,after)==("cancel",0,0),"B veto")
                b.append(tick)
            else:
                check(index==2 and b[-1]==tick and before==prev and
                      (kind,after) in (("cancel",prev),("finish",prev+1)),"debit")
                pending=(tick,1 if after>prev else -1,after)
                prev=after
        if line.startswith("LIVE port="):
            tick,i,code,made,sent,ready=map(int,line.split("=")[1].split(","))
            check((tick,code,sent)==pending and made>=sent and ready>=0,"outlet observer")
            ports.append(dict(job=j,tick=tick,line=i,result=code,made=made,sent=sent,ready=ready))
            pending=None
    check(pending is None and b==list(range(b[0],b[-1]+1,8)),"cadence")
    moves=[p for p in ports if p["result"]==1]
    check([p["line"] for p in moves]==([0]*4+[MID]*4 if play else [0]) and
          any(p["result"]==-1 for p in ports),"withdrawal path")
    if play:
        check([v for t,v in signals]==[0,1,0,1] and signals[1][0]==moves[0]["tick"]+2,"comparator")
        span=lines[lines.index(markers[0]):lines.index(markers[-3])]
        check(not any(",2,finish," in l for l in span),"debit while powered")
    else:
        check(len(signals)==1 and signals[0][1]==1 and ports[0]["result"]==-1,"cold veto")
    return ports


def runtime(m):
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/workshop/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    return ref


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt"]+[j+k for j in ("play","cold") for k in (".bin",".dat",".txt")])
    ref=runtime(m)
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.client.VERSION and m["client"]["libraries"]>0 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    player=(path/"client.txt").read_text().splitlines()
    check(len(player)==4 and player[:2]==["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(m["port"])]
          and player[-1]=="Stopping!" and "players=1" in player[2] and "lines=1000000 stacks=2 time=0" in player[2],"client")
    tables=defaultdict(list)
    for j in ("play","cold"):
        lines=(path/(j+".txt")).read_text().splitlines()
        state=disk(path,j)
        rows=events(lines,j)
        check(rows[-1]["sent"]==state["sent"] and rows[-1]["made"]<=state["made"],"persisted debit")
        seen=defaultdict(list)
        for line in lines:
            if not line.startswith("LIVE reply line="): continue
            i,age,*got=map(int,re.findall(r"\d+",line))
            check(tuple(got[:4]+[sum(got[4:])])==stock(age) and sum(got)==128,"line balance")
            seen[i].append(age)
            tables["reads"].append(dict(job=j,id=i,age=age,ready=got[-2],sent=got[-1]))
        if j=="play":
            check(seen[MID][-2:]==[state["middle"]]*2 and seen[MID+1][-1]>seen[MID+1][-2],"local hold")
        else:
            before=tables["worlds"][0]
            check(f'time={before["time"]} selected={MID} changed=2 made={before["made"]} sent=8 ' in lines[5]
                  and seen[MID][0]==before["middle"]<state["middle"] and seen[0][-1]==state["first"],"cold")
        tables["worlds"].append(state)
        tables["ports"].extend(rows)
    write(tables,out)


if __name__=="__main__":
    cli(report)
