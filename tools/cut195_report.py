"""Pair exact native/physical cuts with observed host calls. Replay gates, raw transfers and recovery."""
from collections import defaultdict
import csv
import gzip
import json
import re
import struct

import cut195_runs as d
import cut195_delay as delay
from cut195_runs import LINE
from industrial188_report import HEADER,held,chunk,nbt,inventory,integer,crc32c
from cross61_report import old,check,cli,write

SESSIONS=("held","release","check")
CUTS=("held-auto","held","release-auto","release","check")
PORTS=tuple((p,7,-60,z,p) for p,z in enumerate((4,10,2,12)))


def native(path):
    data=nbt.compound(gzip.decompress(path.read_bytes()))[b"data"][1][b"contents"][1][b"buildable"][1]
    def words(key):
        tag,raw=data[key]
        check(tag==11 and len(raw)%4==0 and len(raw)>=12 and
              crc32c(raw[:-4])==int.from_bytes(raw[-4:],"big"),"array checksum")
        return raw[:-4]
    stock=words(b"ledger")
    docks=words(b"docks")
    magic,n,*totals=struct.unpack(">II5Q",stock[:48])
    check(magic==0x43480601 and len(stock)==48+32*n,"ledger")
    head,k=struct.unpack(">II",docks[:8])
    check(head==0x43480602 and len(docks)==8+20*k,"docks")
    return tuple(totals),tuple(struct.iter_unpack(">5i",docks[8:])),tuple(struct.iter_unpack(">8i",stock[48:]))


def initial(path,player):
    if not player:
        return (0,0,0,0,0),PORTS
    totals,ports,records=native(path/"seed.dat")
    check(totals==(1,1,2,1,1) and ports==((0,7,-60,4,3),*PORTS[1:],(4,3,-60,5,99999999))
          and not records,"unexpected seed")
    return totals,ports


def inspect(path,label,player):
    totals,ports=initial(path,player)
    current,bound,records=native(path/(label+".dat"))
    pending=label.startswith("held")
    line=LINE+int(label.startswith("release"))
    check(bound==ports+((5,9,-60,7,line),),"stored directory")
    expected=tuple(a+b for a,b in zip(totals,(0,1,1,0,int(not pending))))
    check(current==expected and records==(((LINE,0,0,0,0,0,0,1),) if pending else ()),"stored balance")
    body=path/(label+".bin")
    last=integer(nbt.compound(nbt.decode(body.read_bytes())),b"LastUpdate",4)
    by=chunk(body)
    present=[(x,-60,7) in by for x in (8,10,11)]
    check(all(present) or not any(present),"partial port")
    signal=-1
    actual={}
    if all(present):
        left,right=by[8,-60,7],by[10,-60,7]
        check(left[b"id"]==right[b"id"]==(8,b"minecraft:barrel") and not inventory(left),"raw stock")
        actual=inventory(right)
        check(actual in ({},{0:("minecraft:deepslate_bricks",1)}),"unexpected item")
        signal=integer(by[11,-60,7],b"OutputSignal")
        check(signal in (0,1),"comparator")
    correct=all(present) and signal==len(actual)==int(not pending)
    if not label.endswith("-auto"):
        check(correct,"output")
    if player:
        # The external component-bearing coal is deliberately not accepted as plain fuel.
        prior=chunk(path/"seed.bin")
        for pos,entry in prior.items():
            if b"Items" in entry:
                check(by[pos][b"Items"]==entry[b"Items"],"external stock changed")
        coal,=by[6,-60,12][b"Items"][1][1]
        check(coal[b"id"]==(8,b"minecraft:coal") and integer(coal,b"count")==1 and
              integer(coal[b"components"][1][b"minecraft:custom_data"][1],b"keep")==194,"component stock")
    return dict(stage=label,line=line,ports=len(bound),paid=current[1]-totals[1],coal=current[2]-totals[2],
                held=int(pending),delivered=current[4]-totals[4],barrel=len(actual),signal=signal,
                last_update=last,dock=int(all(present)),aligned=int(correct),
                dat_B=(path/(label+".dat")).stat().st_size,frame_B=(path/(label+".bin")).stat().st_size)


def timeline(path,name):
    with gzip.open(path/(name+".csv.gz"),"rt",encoding="ascii") as f:
        rows=[{k:v if k=="kind" else int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    check(rows and all(r["kind"] in ("save","region","ledger") and 0<=r["start"]<=r["end"] for r in rows),"timing")
    save,=[r for r in rows if r["kind"]=="save" and 5500<=r["tick"]<=6400]
    ledger,=[r for r in rows if r["kind"]=="ledger" and save["start"]<=r["start"]<=r["end"]<=save["end"]]
    check(ledger["thread"]==save["thread"] and ledger["tick"]==save["tick"],"ledger owner")
    body=(path/(name+"-auto.bin")).read_bytes()
    fingerprint=crc32c(body)
    frames=[r for r in rows if r["kind"]=="region" and r["crc"]==fingerprint and r["bytes"]==len(body)
            and r["tick"]<6500]
    check(frames,"pre-stop region frame not observed")
    frame=max(frames,key=lambda r:r["end"])
    def ms(r):
        return round((r["end"]-r["start"])/1e6,5)
    return dict(stage=name,tick=save["tick"],save_ms=ms(save),ledger_ms=ms(ledger),
                matched=len(frames),frame_ms=ms(frame),frame_tick=frame["tick"],
                frame_after_ledger_ms=round((frame["end"]-ledger["end"])/1e6,5),
                frame_after_return_ms=round((frame["end"]-save["end"])/1e6,5),
                other_thread=int(frame["thread"]!=save["thread"]))


def audit(path,name,player):
    with gzip.open(path/(name+".txt.gz"),"rt",encoding="ascii") as f:
        lines=f.read().splitlines()
    check(lines[:6]==HEADER and lines[-1]=="All dimensions are saved","lifecycle")
    check(sum(s.startswith("Sprint completed") for s in lines)==int(name!="check"),"sprint")
    check(not any("rejected=" in s for s in lines),"command failed")
    base,ports=initial(path,player)
    before=tuple(x+y for x,y in zip(base,((0,0,0,0,0) if name=="held" else (0,1,1,0,int(name=="check")))))
    check("ports="+str(len(ports)+int(name!="held"))+" in=%d,%d,%d out=%d,%d "%before in lines[6],"reload")
    check(("mode=scan " if name=="release" else "mode=empty ") in lines[6],"path")
    values=[0,0,0,0,0,0,int(name=="release")]
    routes={p:line for p,*_,line in ports}
    if name!="held": routes[5]=LINE+int(name=="check")
    tick=None
    seen=[]
    attempts=[]
    for line in lines:
        if line=="LIVE reply bound=5 at=9,-60,7 line=5":
            check(5 not in routes,"duplicate machine")
            routes[5]=5
        match=re.match(r"LIVE reply port=5 line=(\d+) ",line)
        if match:
            check(5 in routes,"unbound")
            routes[5]=int(match[1])
        if not line.startswith("LIVE move="):
            continue
        fields=line.split("=")[1].split(",")
        age,p,route,n,out,take,*after,steps=map(int,fields[:-1])
        state=fields[-1]
        if p==0:
            check(age%8==0 and (tick is None or (age==tick+8 and seen==planned)),"clock")
            tick=age
            planned=sorted(routes)
            seen=[]
            fuel,a,b,k,m,x,y=values
            burn=2 if fuel and b else 0
            advanced=int(bool(k or m or burn))
            values[:]=[fuel-bool(burn),a,b-bool(burn),burn,k,x,y+(m==2)]
        check(tick==age and steps==advanced and planned[len(seen)]==p and routes[p]==route,"dispatch order")
        seen.append(p)
        check((state=="POWER" and out==take==-1) or (state in ("BARREL","CORE","CHUNK") and out==take==-2)
              or (state=="OPEN" and out in (0,2)),"gate")
        if p!=5:
            check(n==0 and out<=0 and take<=0 and not any(after),"unexpected legacy transfer")
            continue
        check(route in (5,LINE,LINE+1) and (route==LINE or not any(values)),"wrong line")
        check(n==held(values) and state in ("OPEN","POWER"),"pre-state")
        if state=="OPEN":
            check(out==(2 if values[6] else 0) and take in (0,2,3),"physical transfer")
            if out: values[6]-=1
            if take: values[take%3]+=1
        check(values==after,"post-state")
        attempts.append(dict(stage=name,tick=age,line=route,state=state,give=out,take=take,coal=values[0],
                             slate=values[2],kiln=values[3],mill=values[4],ready=values[6]))
    check(seen==planned and attempts,"end of wave")
    paid=[a["take"] for a in attempts if a["take"]>0]
    given=[a["tick"] for a in attempts if a["give"]>0]
    check(paid==([2,3] if name=="held" else []) and len(given)==int(name=="release"),"conservation")
    check(values==[0,0,0,0,0,0,int(name=="held")],"end state")
    if name!="check":
        check(len(attempts)>=812 and any(r["state"]=="POWER" and r["ready"] for r in attempts),"gate under load")
    else:
        check("[Server] VERIFIED_ONCE" in lines and len(attempts)>=3,"double issue")
    if given:
        check(f"LIVE signal={given[0]+2},5,1" in lines,"timing")
    return attempts


def analyze(path):
    raw=json.loads((path/"manifest.json").read_bytes())
    players=raw["backups"][0]["players"]
    check(bool(players)==path.name.startswith("player"),"seed")
    if path.name.endswith("aged"):
        control=raw["control"]
        check(control["source"]==delay.source() and len(control["delay_ns"])==2 and
              min(control["delay_ns"])>=delay.WAIT*10**9,"control")
    else:
        check("control" not in raw,"unplanned delay")
    files=[s+e for s in SESSIONS for e in (".csv.gz",".txt.gz")]
    files.extend(s+e for s in CUTS+(("seed",) if players else ()) for e in (".dat",".bin"))
    old.manifest(path,files)
    ref=json.loads((d.lab.ROOT/"experiments/162/runs/manifest.json").read_bytes())
    check(raw["sources"]==d.sources() and all(raw[k]==ref[k] for k in ("bundle","mappings","flags"))
          and all(raw["server"][f"lib/{i}.jar"]==v for i,v in enumerate(ref["libraries"])) and
          raw["server"]["live.py"]==raw["sources"]["chronon-loader/buildable/live.py"] and
          {name for name in raw["server"] if name.startswith("mods/")}==
          {"mods/"+name+".jar" for name,*_ in d.build.MODS},"version")
    check(raw["refused"]==["live","checkpoint","unclean","missing"],"fault tests")
    tables=defaultdict(list)
    check([row["stage"] for row in raw["backups"]]==["seed","held","release"],"history")
    size=0
    for i,r in enumerate(raw["backups"]):
        check(r["players"]==players and (r["inherited_B"]>0)==bool(i)
              and 0<r["pack_B"]<=r["logical_B"]-r["inherited_B"],"accounting")
        extra=r["pack_B"]+r["manifest_B"]+64*(i==0)
        size+=extra
        tables["backup"].append(dict(**r,new_B=extra,total_B=size))
    for s in SESSIONS:
        moves=audit(path,s,players)
        tables["attempts"].extend(moves)
        if s!="check":
            event=timeline(path,s)
            first=next(r["tick"] for r in moves if r["take"]>0 or r["give"]>0)
            ready=next(r["tick"] for r in moves if r["ready"] or r["give"]>0)
            cut=inspect(path,s+"-auto",players)
            # Game times in NBT and transfer events share a clock. Agent tick numbers
            # count tickServer calls in this JVM, and have a different origin.
            tables["save"].append(dict(**event,first_transfer=first,first_ready=ready,
                                        frame_last_update=cut["last_update"],aligned=cut["aligned"],
                                        pre_transfer=int(cut["last_update"]<first)))
    cuts={s:inspect(path,s,players) for s in CUTS}
    tables["stock"].extend(cuts.values())
    for a in ("held-auto","release-auto"):
        for b in ("held","release","held-auto","release-auto"):
            x,y=cuts[a],cuts[b]
            delta=x["held"]+y["barrel"]-x["paid"]
            if not b.endswith("-auto"):
                check((delta==0)==(a==b+"-auto"),"bad counterexample")
            tables["pairing"].append(dict(native=a,physical=b,held=x["held"],barrel=y["barrel"],
                                          paid=x["paid"],surplus=delta,dock=y["dock"]))
    return tables


def report(root,out):
    tables=defaultdict(list)
    for case in ("runs","aged","player","player-aged"):
        if case!="runs" and not (root/case).exists():
            continue
        for key,rows in analyze(root/case).items():
            tables[key].extend(dict(case=case,**r) for r in rows)
    write(tables,out)


if __name__=="__main__":
    cli(report)
