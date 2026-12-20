"""Rebuild the ordered transfer, compare online cuts, and charge controller waits to the host tick."""
from collections import defaultdict
from qa_pointer import sources_match
import csv
import gzip
import json
import math
import re
from statistics import mean

from cross61_report import check,cli,write
from industrial188_report import held,HEADER
import epoch203_runs as d


def verify_log(path,job,mode,port,late=False):
    play=job=="play"
    lines=gzip.decompress((path/(job+".txt.gz")).read_bytes()).decode("ascii").splitlines()
    client=(path/(job+"-client.txt")).read_text(encoding="ascii").splitlines()
    expected_client=["Setting user: ChrononTest","Connecting to 127.0.0.1, "+str(port)]
    if play:
        expected_client.append("[Chronon] port=0 line=203 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=0,0,0,0,0,0,0")
    check(client==[*expected_client,"Stopping!"],"isolated client")
    check([l for l in lines if l.startswith(("LIVE module","LIVE tickHook"))]==HEADER,"module order")
    check(sum(l.startswith("Sprint completed") for l in lines)==int(play and mode=="sprint"),"sprint")
    sequence=["RAW","PAID","ROUTED","PRODUCT"] if play else ["REJOIN","PLACED"]
    if late and not play:
        check(mode=="sprint","unexpected incomplete probe")
        sequence=["REJOIN"]
    check([s for s in lines if s.startswith("[Server] VERIFIED_") or s.startswith("ChrononTest ")]==
          ["ChrononTest joined the game",*["[Server] VERIFIED_"+k for k in sequence],"ChrononTest left the game"],
          "player sequence")
    check(lines[-1]=="All dimensions are saved" and lines.count(lines[-1])==(5 if play else 1),"forced saves")
    check([l for l in lines if l.startswith("EPOCH203 ")]==(["EPOCH203 edge","EPOCH203 save"] if play else []),
          "agent boundaries")
    return lines


def timing(path,mode):
    with gzip.open(path/"ticks.csv.gz","rt",encoding="ascii") as f:
        rows=[dict(stage=r["stage"],**{k:int(v) for k,v in r.items() if k!="stage"}) for r in csv.DictReader(f)]
    gates=[r for r in rows if r["stage"]!="-"]
    check([r["stage"] for r in gates]==list(d.STAGES[:-1]),"incomplete checkpoints")
    check(all(r["tick"]==i and min(r["wall"],r["cpu"],r["alloc"])>=0 and
              r["wall"]>=r["save"]+r["barrier"] and
              ((r["save"]>0)==(r["barrier"]>0)==(r["stage"]!="-"))
              for i,r in enumerate(rows,1)),"timing")
    check(all(b["begin"]>=a["begin"]+a["wall"] for a,b in zip(rows,rows[1:])),"clock")
    check(gates[3]["tick"]==6000,"natural deadline")
    span=(gates[3]["begin"]-gates[2]["begin"])/1e9
    check((span>200)==(mode=="normal"),"pacing")
    def distribution(name,sample):
        times=sorted(r["wall"]/1e6 for r in sample)
        def p(f): return round(times[math.ceil(f*len(times))-1],6)
        return dict(population=name,n=len(times),mean_ms=round(mean(times),6),p50_ms=p(.5),p95_ms=p(.95),
                    p99_ms=p(.99),max_ms=p(1),over50=sum(t>50 for t in times),
                    over50_pct=round(100*sum(t>50 for t in times)/len(times),5),
                    avg_cpu_ms=round(mean(r["cpu"] for r in sample)/1e6,6),
                    avg_alloc_B=round(mean(r["alloc"] for r in sample)))
    costs=[dict(stage=r["stage"],tick=r["tick"],elapsed_s=round((r["begin"]-rows[0]["begin"])/1e9,3),
                save_ms=r["save"]/1e6,barrier_ms=r["barrier"]/1e6,full_ms=r["wall"]/1e6,
                cpu_ms=r["cpu"]/1e6,alloc_B=r["alloc"]) for r in gates]
    return costs,[distribution("all",rows),distribution("without_gate",[r for r in rows if r["stage"]=="-"])]


def mixed(cuts):
    """Cross the ledger, block inventories and player records from real captures."""
    rows=[]
    for l in ("raw","held","barrel","player"):
        for b in ("raw","held","barrel","player"):
            for p in ("raw","held","barrel","player"):
                ledger,barrel,player=cuts[l],cuts[b],cuts[p]
                stone=player["raw"]+player["product"]+ledger["pending"]+barrel["barrel"]-1
                fuel=ledger["accepted"]+barrel["coal"]-1
                paid=ledger["delivered"]-barrel["barrel"]-player["product"]
                rows.append(dict(ledger=l,physical=b,player=p,stone_surplus=stone,coal_surplus=fuel,
                                 delivery_delta=paid,balanced=int(stone==fuel==paid==0),same=int(l==b==p)))
    return rows


def replay(lines,job):
    """Slow one-line oracle. Every port attempt must be present even on unchanged ticks."""
    cold=job=="cold"
    routes=[203,1,203,3] if cold else list(range(4))
    ready,=[l for l in lines if l.startswith("LIVE ready")]
    header=("ports=4 in=1,0,1 out=1,0" if cold else "ports=4 in=0,0,0 out=0,0")
    check(header+" active=0 records=0 " in ready and ("mode=scan" if cold else "mode=empty") in ready,"load")
    order=[]
    signals=[]
    moves=[]
    states=defaultdict(lambda:[0]*7)
    tick=None
    attempts=0
    for l in lines:
        change=re.match(r"LIVE reply port=(\d+) line=(\d+) ",l)
        if change:
            p,target=map(int,change.groups())
            routes[p]=target
            order.append((p,target))
        if l.startswith("LIVE signal="):
            a,p,y=map(int,l.split("=")[1].split(","))
            if p==2: signals.append((a,y))
        if not l.startswith("LIVE move="): continue
        fields=l.split("=")[1].split(",")
        age,p,line,before,give,take,*recorded,advanced=map(int,fields[:-1])
        if p==0:
            check(age%8==0 and (tick is None or age==tick+8),"gap in work")
            tick=age
            n=0
            for v in states.values():
                fuel,a,b,k,m,x,y=v
                burn=int(bool(fuel and a))
                v[:]=[fuel-burn,a-burn,b,burn,k,x+(m==1),y]
                n+=int(bool(k or m or burn))
        check(age==tick and p==attempts%4 and line==routes[p] and n==advanced,"order or clock")
        attempts+=1
        v=states[line]
        check(held(v)==before,"prior inventory")
        if fields[-1]=="POWER":
            check(give==take==-1,"veto")
        else:
            check(fields[-1]=="OPEN" and give==int(bool(v[5])) and take in (0,1,3),"open transfer")
            v[5]-=give
            if take: v[take%3]+=1
        check(recorded==v,"state mismatch")
        if give>0 or take>0 or (p==0 and advanced):
            moves.append(dict(job=job,tick=tick,port=p,line=line,give=give,take=take,advanced=n,held=held(v)))
    check(attempts>0 and attempts%4==0 and not any(held(v) for v in states.values()),"pending work")
    check(order==([(2,203)] if cold else [(0,203),(2,203),(2,3)]),"route sequence")
    if cold:
        check(not moves and [y for t,y in signals]==[0],"repeated delivery")
    else:
        changed=[(r["port"],r["line"],r["give"],r["take"]) for r in moves if r["give"]>0 or r["take"]>0]
        check(changed==[(0,203,0,1),(2,203,0,3),(2,203,1,0)],"physical transfers")
        check([y for t,y in signals]==[0,1,0] and signals[1][0]==moves[-1]["tick"]+2 and
              signals[2][0]>signals[1][0],"comparator")
    return moves,dict(job=job,attempts=attempts,waves=attempts//4,last_tick=tick,
                      transfers=sum(r["give"]>0 or r["take"]>0 for r in moves),
                      rise=signals[1][0] if not cold else -1,fall=signals[2][0] if not cold else -1)


def physical(path,stage):
    """Read actual palette indices at the placement target. A palette entry alone proves nothing."""
    data=d.nbt.compound(d.nbt.decode((path/(stage+".bin")).read_bytes()))
    sections=data[b"sections"][1][1]
    section,=[e for e in sections if d.integer(e,b"Y",1)==-4]
    states=section[b"block_states"][1]
    palette=states[b"palette"][1][1]
    bits=max(4,(len(palette)-1).bit_length())
    packed=states[b"data"][1]
    def block(x,y,z):
        word,slot=divmod((y+64)*256+z*16+x,64//bits)
        n=int.from_bytes(packed[8*word:8*word+8],"big")
        i=(n>>(slot*bits))&((1<<bits)-1)
        return palette[i][b"Name"][1].decode("ascii")
    placed=block(3,-60,5)
    check(placed==("minecraft:stone_bricks" if stage=="cold" else "minecraft:air"),"physical placement")
    return dict(chunk_update=d.integer(data,b"LastUpdate",4),placed=int(placed=="minecraft:stone_bricks"),
                hopper=int(block(8,-61,2)=="minecraft:hopper"))


def analyze(path,mode):
    m=json.loads((path/"meta.json").read_bytes())
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_bytes())
    check(m["mode"]==mode and sources_match(m["sources"],d.sources()),"sources")
    check(m["client"]["jar"]==d.p.client.CLIENT and m["client"]["version"]==d.p.VERSION
          and m["client"]["libraries"]==54 and all(m[k]==ref[k] for k in ("bundle","mappings","flags")),"version")
    check(all(m["install"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          m["install"]["live.py"]==m["sources"]["chronon-loader/buildable/live.py"] and
          {p for p in m["install"] if p.startswith("mods/")}=={"mods/"+name+".jar" for name,*_ in d.old.build.MODS},
          "host")
    files=d.lab.manifest(path)
    files.pop("meta.json")
    check(files==m["files"],"recording changed")
    check(m["faults"]==["stale_player","missing_pack"] and m["verified_restore"] is True,"recovery")
    late=m.get("late",False)
    if late:
        check(m["continuation"]==d.lab.digest(d.lab.ROOT/"tools/epoch203_resume.py"),"offline continuation")
    stats=m["stats"]
    check([r["stage"] for r in stats]==["raw","held","barrel","player"] and
          all(r["files"]>0 and 0<r["pack_B"]<=r["logical_B"]-r["inherited_B"] and r["manifest_B"]>0
              and (r["inherited_B"]==0)==(r["stage"]=="raw") for r in stats),"backup")
    costs,ticks=timing(path,mode)
    tables=dict(checkpoints=costs,timing=ticks,storage=stats,events=[],audit=[])
    for job in ("play","cold"):
        lines=verify_log(path,job,mode,m["port"],late)
        moves,audit=replay(lines,job)
        audit["placement_probe"]=("missed" if late else "observed") if job=="cold" else "-"
        tables["events"].extend(moves)
        tables["audit"].append(audit)
    cuts={}
    for stage in d.STAGES:
        carried=m["players"][stage]
        check(len(carried)==2 and carried in ([0,0],[1,0],[0,1]),"player projection")
        r=d.validate(path,stage,carried)|physical(path,stage)
        r["surplus"]=r["barrel"]+r["placed"]+r["pending"]+r["raw"]+r["product"]-1
        check(stage=="natural" or r["surplus"]==0,"conservation")
        cuts[stage]=r
    check(d.native(path/"cold.dat")==d.native(path/"player.dat"),"cold ledger")
    def same_as(stage,ext):
        return int((path/("natural."+ext)).read_bytes()==(path/(stage+"."+ext)).read_bytes())
    tables["natural"]=[dict(interval_s=round(costs[3]["elapsed_s"]-costs[2]["elapsed_s"],3),
        same_barrel_frame=same_as("barrel","bin"),same_player_frame=same_as("player","bin"),
        same_barrel_dat=same_as("barrel","dat"),same_player_dat=same_as("player","dat"),
        player=cuts["natural"]["product"],bucket=cuts["natural"]["barrel"],surplus=cuts["natural"]["surplus"])]
    tables["stock"]=list(cuts.values())
    tables["mix"]=mixed(cuts)
    return m,tables


def report(root,out):
    data=defaultdict(list)
    prior=None
    for mode in ("normal","sprint"):
        m,tables=analyze(root/"runs"/mode,mode)
        if prior:
            check(all(m[k]==prior[k] for k in ("seed","install","client","observer")),"different fixture")
        prior=m
        for name,rows in tables.items():
            data[name].extend(dict(mode=mode,**r) for r in rows)
    write(data,out)


if __name__=="__main__":
    cli(report)
