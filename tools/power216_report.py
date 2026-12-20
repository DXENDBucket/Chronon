"""Rebuild each physical network, factory and warehouse transfer, then decode all three cuts."""
from qa_pointer import sources_match
from collections import defaultdict
from network202_report import geometry,physical,placed
import gzip
import json
import re
import struct

import power216_runs as d
from depot209_report import ledger
from cross61_report import old,cli,write,check
from industrial188_report import chunk,held,nbt,inventory,integer,crc32c,ZERO

SLOT=99_999_999
CUTS={"play":(1,1,1,0),"resume":(1,1,1,1),"reopen":(1,1,1,1)}
PAID=(1,1,3,1,1)
HEADER=["LIVE module="+key+" provider=example."+key.capitalize() for key in d.ORDER]+["LIVE tickHook=1"]
MARKS={"play":["UNLOADED","STILL_UNLOADED","RAW","PAID","INPUT","OUTPUT","CORE","CUT","JOIN","SATURATED","LOCKED",
               "MINED","RECLAIMED","RECONNECTED","ROUTED","PRODUCT","PLACED"],"resume":["RELOADED"],"reopen":["ONCE"]}


def power(file):
    data=nbt.compound(gzip.decompress(file.read_bytes()))[b"data"][1][b"contents"][1][b"depot"][1]
    kind,v=data[b"power"]
    check(kind==11 and len(v)>=36 and crc32c(v[:-4])==int.from_bytes(v[-4:],"big"),"power CRC")
    magic,n,burned,lit,cut=struct.unpack(">II3Q",v[:32])
    check(magic==0x43480904 and n<=1024 and len(v)==36+20*n,"power format")
    rows=tuple(struct.iter_unpack(">5I",v[32:-4]))
    check(sum(r[-1] for r in rows)==4*burned-3*lit-cut,"charge")
    return (burned,lit,cut),rows


class Grid:
    def __init__(self,job):
        self.job=job
        self.charge=[0]*5
        self.recipe=["auto"]*5
        self.supply=[(i,i) for i in range(5)]
        self.burned=self.lit=self.cut=0
        self.trace=[]
        if job!="play":
            self.charge[4]=4
            self.recipe[0]="stone"
            self.supply[0]=(4,4)
            self.supply[3]=(4,3)
            self.burned,self.lit,self.cut=3,2,2

    def configure(self,row):
        match=re.fullmatch(r"LIVE reply grid=(\d) recipe=(\w+) charge=(\d+)/16 supply=(\d)\((\d+)\)/(\d)\((\d+)\)",row)
        check(match,"grid reply")
        line,mode,charge,a,av,b,bv=match.groups()
        i,x,y=map(int,(line,a,b))
        check(mode in ("auto","stone","slate","pause") and
              [self.charge[k] for k in (i,x,y)]==list(map(int,(charge,av,bv))),"grid balance")
        self.recipe[i]=mode
        self.supply[i]=(x,y)

    def step(self,tick,states,rows,tables):
        # Reconstruct connectivity and the set of powered cores for this layout from port observations.
        # Port redstone does not change during the service loop in this specific fixture.
        pipes=next(r for r in rows if r.startswith("LIVE pipes="))
        labels={int(r.split(",")[1]):r.rsplit(",",1)[1] for r in rows[:rows.index(pipes)] if r.startswith("LIVE move=")}
        n=int(pipes.split(",")[2])
        joined=geometry(4 in labels,n)[2]
        queried=set()
        expected=[]
        def enabled(i):
            queried.add(i)
            return labels.get(i) in ("CUT","OPEN")
        for i,q in sorted(states.items()):
            if q[0] and enabled(i) and self.charge[i]<=12:
                q[0]-=1
                self.charge[i]+=4
                self.burned+=1
                expected.append("LIVE burn=%d,%d,%d,%d"%(tick,i,q[0],self.charge[i]))
        changes=len(expected)
        for i,q in sorted(states.items()):
            if not sum(q[1:5]) or not enabled(i): continue
            def draw(cost):
                for g in self.supply[i]:
                    if not self.charge[g] or g!=i and not joined or not enabled(g): continue
                    if self.charge[g]>=cost:
                        self.charge[g]-=cost
                        return g
                return -1
            _,a,b,k,m,x,y=q
            q[4]=0
            if m: q[4+m]+=1
            mill=draw(1) if k else -1
            if mill>=0:
                q[3],q[4]=0,k
                self.cut+=1
            kind=0
            if not q[3]:
                if a and self.recipe[i] in ("auto","stone"): kind=1
                elif b and self.recipe[i] in ("auto","slate"): kind=2
            kiln=draw(3) if kind else -1
            if kiln>=0:
                q[kind]-=1
                q[3]=kind
                self.lit+=1
            changes+=bool(m or kiln>=0 or mill>=0)
            expected.append("LIVE motor="+",".join(map(str,(tick,i,m,mill,kind,kiln,*q))))
            tables["motors"].append(dict(job=self.job,tick=tick,line=i,mode=self.recipe[i],joined=int(joined),
                east=labels.get(4,"absent"),finished=m,millSource=mill,recipe=kind,kilnSource=kiln))
        summary=(tick,len(queried),self.burned,self.lit,self.cut,sum(self.charge))
        check(sum(self.charge)==4*self.burned-3*self.lit-self.cut,"charge")
        expected.append("LIVE power="+",".join(map(str,summary)))
        check(expected==self.trace,"energy sequence "+str(tick))
        self.trace.clear()
        tables["energy"].append(dict(job=self.job,tick=tick,checks=len(queried),burned=self.burned,lit=self.lit,
                                     cut=self.cut,east=self.charge[4],west=self.charge[3],stored=sum(self.charge)))
        return changes


def rules_for(j):
    rules={0:(0,SLOT,1,0) if j=="play" else (0,SLOT,0,2),3:(0,SLOT,0,2),4:(0,SLOT,0,1)}
    return rules


def disk(path,j):
    paid,roads,entries,counts,rules,bins=ledger(path/(j+".dat"))
    counts_grid,power_rows=power(path/(j+".dat"))
    check(counts_grid==(3,2,2) and power_rows==((0,4,4,1,0),(3,4,3,0,0),(4,4,4,0,4)),"energy cut")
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
                      integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==216,"item components")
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
                putStone=counts[0],putSlate=counts[1],pickedStone=counts[2],pickedSlate=counts[3],
                bins=len(bins),power_B=36+20*len(power_rows),storedEnergy=sum(v[-1] for v in power_rows),
                ledger_B=52,docks_B=12+24*len(roads),stock_B=48+20*(len(rules)+len(bins)))


def events(lines,j,tables):
    check(lines[:len(HEADER)]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    totals=list((0,)*5 if j=="play" else PAID)
    counts=list((0,)*4 if j=="play" else CUTS["play" if j=="resume" else "resume"])
    bin=[0,int(j=="resume")]
    check("in=%d,%d,%d out=%d,%d active=0 records=0 " % tuple(totals) in lines[len(HEADER)] and
          "cells=%d put=%d,%d pick=%d,%d " % (sum(bin),*counts) in lines[len(HEADER)] and
          ("mode=scan " if j=="resume" else "mode=empty ") in lines[len(HEADER)],"reload")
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
    grid=Grid(j)
    check("fuelBurned=%d kiln=%d mill=%d stored=%d " % (
          grid.burned,grid.lit,grid.cut,sum(grid.charge)) in lines[len(HEADER)],"energy reload")
    # Power summaries are emitted immediately before each pipe summary.
    summaries=[s for s in lines if s.startswith("LIVE power=")]
    for pos,row in enumerate(lines):
        if row.startswith("LIVE reply grid="):
            check(not wave,"grid command")
            grid.configure(row)
        if row.startswith(("LIVE burn=","LIVE motor=")):
            check(not wave,"unexpected generation")
            grid.trace.append(row)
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
            check(len(summaries)>len(waves) and lines[pos-1]==summaries[len(waves)],"power summary order")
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
            check(len(summaries)>len(waves),"missing power")
            grid.trace.append(summaries[len(waves)])
            changed=grid.step(tick,states,lines[pos:],tables)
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
    check(len(summaries)==len(waves) and not grid.trace and grid.charge==[0,0,0,0,4] and
          (grid.burned,grid.lit,grid.cut)==(3,2,2),"end charges")
    check(grid.recipe==["stone","auto","auto","auto","auto"] and
          grid.supply==[(4,4),(1,1),(2,2),(4,3),(4,4)],"end grid")
    check(moves and not wave and not pending and tuple(totals)==PAID and tuple(counts)==CUTS[j] and
          rules==rules_for(j) and sum(held(v) for v in states.values())==0,"end cut")
    if j=="play":
        check([(r["port"],r["take"]) for r in moves if r["take"]>0]==[(0,1),(4,3),(4,3),(3,2),(3,3)] and
              [(r["port"],r["give"]) for r in moves if r["give"]>0]==[(0,1),(4,1),(3,2)] and
              {r["reason"] for r in moves if r["port"]==4 and r["binStone"]}>={"POWER","CUT"} and
              {r["give"] for r in moves if r["port"]==3 and r["action"]=="ship"}>={-2,-3} and
              any(r["give"]==-3 and r["action"]=="store" for r in moves),"route, gate and blockage")
        motors=tables["motors"]
        check([(r["line"],r["kilnSource"],r["east"]) for r in motors if r["kilnSource"]>=0]==
              [(0,4,"OPEN"),(3,3,"POWER")] and
              [(r["line"],r["millSource"]) for r in motors if r["millSource"]>=0]==[(0,4),(3,3)] and
              any(r["line"]==0 and r["mode"]=="slate" and r["recipe"]==0 for r in motors) and
              any(r["line"]==0 and r["mode"]=="stone" and r["recipe"]==1 and not r["joined"]
                  and r["kilnSource"]<0 for r in motors),"power routing")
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
          m["server"]["live.py"]==m["sources"]["chronon-loader/power/live.py"] and
          {p for p in m["server"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.build.MODS}
          and m["flags"]==ref["flags"],"runtime")
    check(sources_match(m["sources"],d.sources()) and m["client"]["jar"]==d.client.CLIENT and
          m["client"]["version"]==d.VERSION and m["client"]["libraries"]==54 and
          all(m[k]==ref[k] for k in ("bundle","mappings")),"inputs")
    client=(path/"client.txt").read_text().splitlines()
    play=(path/"play.txt").read_text().splitlines()
    commands=[l.replace("LIVE reply ","[Chronon] ") for l in play[:play.index("ChrononTest left the game")]
              if re.match("LIVE reply (?:port|bound|mode|outlet|bank|grid)=",l)]
    check(client==["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(m["port"]),*commands,"Stopping!"] and
          [s.split()[1].split("=")[0] for s in commands]==[
            "outlet","outlet","grid","grid","grid","bound","port","outlet","mode","port","grid",
            "grid","port","grid","mode","bank","bank","port"],"client")
    tables=defaultdict(list)
    for j in CUTS:
        tables["stock"].append(disk(path,j))
        events((path/(j+".txt")).read_text().splitlines(),j,tables)
    write(tables,out)


if __name__=="__main__":
    cli(report)
