"""Check actual interaction order, raw inventories, redstone delay and native state across a cold start."""
from qa_pointer import sources_match
import gzip
import json
import re
import struct
from collections import defaultdict

import play172_runs as d
from line48_report import integer,inventory,nbt
from cross61_report import old,cli,write,check

HEADER=["LIVE module=press provider=example.Press","LIVE module=breaker provider=example.Breaker",
        "LIVE module=panel provider=example.Panel","LIVE tickHook=1"]
N=311296


def stock(age,depth=2):
    # Independent scalar transition order at a single lane.
    tail=(depth-1)*64
    supply,pipe,press,product=64,0,0,0
    for step in range(0,age,8):
        if step and step%512==0 and tail:
            check(supply==0,"supply")
            tail-=64
            supply+=64
        product+=press
        press=pipe
        pipe=int(supply>0)
        supply-=pipe
    return tail,supply,pipe,press,product


def state(path):
    tag=nbt.compound(gzip.decompress(path.read_bytes()))[b"data"][1][b"contents"][1][b"fleet"][1]
    check(integer(tag,b"archived",4)==0,"ledger")
    kind,raw=tag[b"state"]
    check(kind==11 and len(raw)%8==0 and len(raw)>=24,"codec")
    magic,n,depth,phase,selected,made,*pairs=struct.unpack(">"+"i"*(len(raw)//4),raw)
    check((magic,n,depth)==(0x43483201,N,2) and 0<=phase<=1033 and 0<=selected<n,"fleet")
    exceptions=dict(zip(pairs[::2],pairs[1::2]))
    check(list(exceptions)==sorted(pairs[::2]) and all(0<=i<n and 0<=a<phase for i,a in exceptions.items()),"exceptions")
    count=stock(phase)[4]*(n-len(exceptions))+sum(stock(i)[4] for i in exceptions.values())
    check(count==made,"output mass")
    return phase,selected,made,exceptions


def disk(folder,j):
    phase,target,made,ex=state(folder/(j+".dat"))
    check(target==N//2 and set(ex)=={0,N//2},"held positions")
    root=nbt.compound(nbt.decode((folder/(j+".bin")).read_bytes()))
    blocks=root[b"block_entities"][1][1]
    by={(integer(e,b"x"),integer(e,b"y"),integer(e,b"z")):e for e in blocks}
    check(len(blocks)==len(by) and integer(root,b"xPos")==integer(root,b"zPos")==0,"layout")
    def container(x,y,z,name,units,kind="barrel"):
        obj=by[x,y,z]
        item={0:("minecraft:"+name,units)} if units else {}
        check(obj[b"id"]==(8,("minecraft:"+kind).encode()) and inventory(obj)==item,"inventory "+str((x,y,z)))
    count=7 if j=="play" else 8
    container(4,-60,7,"cobblestone",64)
    container(6,-60,4,"dirt",3 if j=="cold" else 0)
    container(6,-59,4,"",0,"hopper")
    container(8,-60,4,"stone",count)
    container(6,-60,10,"cobblestone",16)
    container(8,-60,10,"",0)
    for z,want in ((4,1),(10,0)):
        t=by[9,-60,z]
        check(t[b"id"]==(8,b"minecraft:comparator") and integer(t,b"OutputSignal")==want,"signal")
    return dict(job=j,made=made,common=phase,zero=ex[0],middle=ex[target],items=count,signal=1)


def trace(lines,j):
    check(lines[:4]==HEADER and lines[-1]=="All dimensions are saved","startup and stop")
    rows=[]
    signals=[]
    for l in lines:
        if l.startswith("LIVE event="):
            time,cell,kind,prev,after=l.split("=")[1].split(",")
            rows.append(dict(job=j,time=int(time),cell=int(cell),kind=kind,prev=int(prev),after=int(after)))
        if l.startswith("LIVE signals="):
            signals.append(tuple(map(int,l.split("=")[1].split(","))))
    check(rows and all((x["time"],x["cell"])<(y["time"],y["cell"]) for x,y in zip(rows,rows[1:])),"event order")
    b=[x for x in rows if x["cell"]==1]
    check(b and len(b)>1 and [x["time"] for x in b]==list(range(b[0]["time"],b[-1]["time"]+1,8)) and
          all(x["kind"]=="cancel" and not x["prev"] and not x["after"] for x in b),"powered veto")
    count=7 if j=="cold" else 0
    first=None
    cancelled=0
    for x in rows:
        check(x["cell"] in (0,1) and x["time"]%8==0,"cadence")
        if x["cell"]: continue
        check(x["prev"]==count,"observer before")
        if x["kind"]=="cancel":
            check(count==0,"late veto")
            cancelled+=1
        else:
            check(x["kind"]=="finish","unknown event")
            if first is None: first=x["time"]
            count+=1
        check(x["after"]==count,"observer after")
    if j=="play":
        check(count==7 and cancelled>0 and len(signals)==2 and signals[0][1:]==(0,0)
              and signals[1]==(first+2,1,0),"comparator delay")
        marks=[l for l in lines if "PROOF_" in l]
        check(marks==["[Server] PROOF_"+name for name in
              ("HOLD","RESUME","OPEN","STILL_OPEN","CLOSED","SECOND_HOLD")],"clicks")
        window=lines[lines.index(marks[2])+1:lines.index(marks[3])]
        check(any(",0,finish,6,7" in l for l in window),"not open during hopper transfer")
        check(lines.index("ChrononTest joined the game")<lines.index(marks[0])<lines.index(marks[-1])<
              lines.index("ChrononTest left the game") and "LIVE reply Active batch retained" in lines,"client lifecycle")
    else:
        check(count==8 and len(signals)==1 and signals[0][1:]==(1,0),"cold state")
    return rows


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["client.txt"]+[j+k for j in ("play","cold") for k in (".bin",".dat",".txt")])
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.client.VERSION and m["client"]["libraries"]>0 and
          all(m[k]==ref[k] for k in ("bundle","mappings","flags")),"inputs")
    check(all(m["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["server"]["live.py"]==m["sources"]["chronon-loader/live/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS},"runtime")
    player=(path/"client.txt").read_text().splitlines()
    check(len(player)==4 and player[:2]==["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(m["port"])]
          and player[-1]=="Stopping!" and "players=1" in player[2] and "lines=311296 stacks=2 phase=0/" in player[2],"unmodified join")
    result=defaultdict(list)
    for j in ("play","cold"):
        lines=(path/(j+".txt")).read_text().splitlines()
        result["events"].extend(trace(lines,j))
        result["worlds"].append(disk(path,j))
        if j=="play": check(player[2].replace("[Chronon]","LIVE reply") in lines,"reply")
        else:
            prev=result["worlds"][0]
            check(f'phase={prev["common"]}/1033 selected=155648 exceptions=2 produced={prev["made"]} ' in lines[4],"cold load")
        seen=defaultdict(list)
        for line in lines:
            if not line.startswith("LIVE reply line="): continue
            i,age,*got=map(int,re.findall(r"\d+",line))
            check(tuple(got)==stock(age) and sum(got)==128,"individual lane")
            seen[i].append(age)
            result["reads"].append(dict(job=j,line=i,age=age,product=got[-1]))
        h=0 if j=="play" else N//2
        check(seen[h][0]==seen[h][1] and seen[h+1][1]>seen[h+1][0],"local stop")
        if j=="cold":
            check(seen[h][0]==prev["middle"] and seen[h][2]>seen[h][1] and
                  result["worlds"][-1]["common"]-prev["common"]==result["worlds"][-1]["zero"]-prev["zero"],
                  "resume")
    write(result,out)


if __name__=="__main__":
    cli(report)
