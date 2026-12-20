"""Join matched content and client observations with original server effects, without reading live worlds."""
from collections import defaultdict,Counter
from pathlib import Path
from unittest.mock import patch
import csv
import struct
import revision290_runs as d
import empty287_report as prev
import packet268_report as packet
import visit255_report as v
import window289_report as window
from visit255_report import check,write,cli,read
from place266_report import nbt,inventory


def cadence(cmd,count):
    cycle=list(range(1,8))+[0]
    route=cycle*7+(cycle*2+cycle[:4]*2+cycle[4:]*2)*6
    check(len(cmd)==768 and count==8,"world count")
    targets=[]
    for k,r in enumerate(cmd):
        interval=16 if k<384 else 32>>(k//128)
        move=k>=128 and (k%interval==0 or 384<=k<512 and k%16==2)
        x=10+512*route[len(targets)] if move else 0
        check(r["step"]==k+1 and r["x"]==x and bool(r["ns"])==move,"cadence")
        if move:targets.append((x+0.5,3.5))
    check(len(targets)==248,"moves")
    return targets


def mask(blob,allowed=(3,4)):
    tree=nbt.compound(nbt.decode(blob))
    section,=[e for e in tree[b"sections"][1][1] if e[b"Y"]==(1,b"\xfc")]
    states=section[b"block_states"][1]
    palette=[e[b"Name"][1] for e in states[b"palette"][1][1]]
    check(2<=len(palette)<=16,"fixture palette")
    buf=states[b"data"][1]
    def block(pos):
        word=struct.unpack_from(">Q",buf,8*(pos//16))[0]
        return palette[(word>>(4*(pos%16)))&15]
    places={4*256+16*z+11:1<<(z-3) for z in allowed}
    found={i for i in range(4096) if block(i)==b"minecraft:stone_bricks"}
    check(found<=places.keys() and all(block(i)==b"minecraft:air" for i in places.keys()-found),"foreign edit")
    return sum(places[p] for p in found)


def rows(path):
    with path.open(encoding="ascii") as file:return list(csv.DictReader(file))


def actions(tables,j,path,events):
    clicks=rows(path/f"{j}-actions.csv")
    packets=[e for e in events if e["event"]=="packet"]
    faces=[e for e in events if e["event"]=="face"]
    check(len({e["b"] for e in packets})==len(packets)==len(clicks)==14,"actual uses")
    check([e["a"] for e in events if e["event"]=="equipped"]==[14],"paid")
    controls=[e for e in events if e["event"]=="order"]
    views=rows(path/f"{j}-view.csv")
    recv=[r for r in read(path/f"{j}-receive.csv.gz") if r["accepted"] and r["x"]]
    check(len(views)==len(recv),"application coverage")
    state=defaultdict(int)
    built=0
    for i,(click,request) in enumerate(zip(clicks,packets)):
        x,z=int(click["x"]),int(click["z"])
        idx=(i//7)*8+i%7
        start,stop=controls[idx:idx+2]
        check(x==start["x"]==request["x"] and z==3+i//7 and
              int(click["began"])<=int(click["call"])<=int(click["end"]),"target order")
        cut=next(e["ns"] for e in events if e["event"]=="handled" and e["ns"]>=request["ns"])
        chain=[e for e in events if request["ns"]<=e["ns"]<=cut and e["event"] in packet.KEYS]
        status=packet.classify([(e["event"],e["a"]) for e in chain])
        success=status=="use"
        if success:
            face,=[e for e in faces if request["ns"]<=e["ns"]<=cut]
            back,=[e for e in chain if e["event"]=="placed"]
            built+=1
            check(face["x"]==x and face["a"]==z and back["a"]==x*32+21 and
                  back["b"]==14-built and back["c"] in (0,2),"face or count")
            state[x]|=1<<(z-3)
        ack=next((e for e in events if e["event"]=="ack" and e["b"]==request["c"]),None)
        if status=="awaiting":check(not ack or ack["ns"]>=request["ns"],"expected pending")
        if success:check(ack and ack["ns"]<request["ns"],"confirmation")
        previous=[r for r in recv if r["x"]==x]
        check(previous[z-3]["epoch"]<=int(click["began"]),"application")
        tables["action"].append(dict(job=j,x=x,z=z,step=start["step"],status=status,saved=int(success),
            apply=previous[z-3]["epoch"]-start["epoch"],predicted=click["result"],
            client_x=click["px"],server_x=request["a"]/2,seq=request["b"],number=request["c"],
            ack=ack["ns"]-start["ns"] if ack else -1,packet=request["ns"]-start["ns"],
            handled=cut-start["ns"],use=back["ns"]-start["ns"] if success else -1,exit=stop["ns"]-start["ns"]))
    sent=defaultdict(list)
    for e in events:
        if e["event"]=="send":sent[e["x"]].append(e)
    matched={}
    for x in range(32,225,32):
        data=[v for v in read(path/f"{j}-receive.csv.gz") if v["x"]==x]
        check(len(data)==len(sent[x]),"send count")
        for event,frame in zip(sent[x],data):
            if frame["accepted"]:matched[x,frame["epoch"]]=event
    for row,frame in zip(views,recv):
        x=frame["x"]
        e=matched[x,frame["epoch"]]
        expected=sum(1<<(q["a"]-3) for q in faces if q["x"]==x and q["ns"]<e["ns"])
        check(int(row["x"])==x and int(row["epoch"])>=frame["epoch"] and int(row["mask"])==expected,
              "client contents differ from successful writes")
        tables["frame"].append(dict(job=j,x=x,step=e["step"],sent=e["ns"],mask=expected,epoch=frame["epoch"]))
    left=sum(inventory((path/f"{j}-player{i}.bin").read_bytes()) for i in range(2))
    for i in range(1,8):
        value=mask((path/f"{j}-site{i}.bin").read_bytes())
        check(value==state[32*i],"wrong saved site")
        tables["site"].append(dict(job=j,x=32*i,mask=value))
    check(left+built==14 and built==len(faces),"stock")
    tables["bricks"].append(dict(job=j,built=built,left=left,frames=len(views)))

def trace(tables,j,path,result,mode,leases):
    events=v.parse(path/(j+"-visit.csv.gz"))
    check(events[-1]["event"]=="end" and events[-1]["a"]==6 and events[-1]["b"]==0 and
          not any(e["event"] in ("grant","drop") for e in events),"observer")
    check(all(a["ns"]<=b["ns"] for a,b in zip(events,events[1:])),"server times")
    v.calibration(tables,j,path,events)
    controls=[e for e in events if e["event"]=="order"]
    check([(e["step"],e["x"]*16+10) for e in controls]==[(r["step"],r["x"]) for r in
          read(path/f"{j}-pace233.csv.gz") if r["x"]],"command")
    players=[e for e in events if e["event"]=="player"]
    check(len(players)==767 and all(e["step"]==i for i,e in enumerate(players,2)),"player timeline")
    applied=[e for e in events if e["event"]=="applied"]
    check([(e["step"],e["x"]) for e in applied]==[(e["step"],e["x"]) for e in controls],"invoked")
    for e,after in zip(controls,applied):
        if e["step"]==768:
            check(e["x"]==0,"return to factory")
            continue
        got=players[e["step"]-1]
        check(got["ns"]>=after["ns"] and e["x"]==got["x"] and got["a"]==e["x"]*32+21,"player")
    window.visits(tables,j,path)
    actions(tables,j,path,events)
    prev.proofs(tables,j,path,enabled=False,monitor=False)
    for idx in (8,9):
        check(not (path/f"{j}-unvisited{idx}.bin").read_bytes() and
              (path/f"{j}-unvisited{idx}.txt").read_text().split()[-1]=="0","preview")
    check(not (path/f"{j}-proof.csv").read_text().strip().count("\n"),"scanner")
    stock=tables["stock"][-1]
    check(stock["physical"]==40960 and not stock["native"],"factory")
    late=read(path/f"{j}-tail247.csv.gz")
    check(len(late)==768 and all(t["tail"]==i for i,t in enumerate(late,1)),"recovery")
    tables["after"].append(dict(job=j,alloc=sum(r["alloc"] for r in late),span=sum(r["span"] for r in late),
             sent=sum(e["event"]=="send" and e["step"]>768 for e in events),
             unloaded=sum(e["event"]=="unload" and e["step"]>768 for e in events)))


def revisions(tables,j,path):
    raw=read(path/f"{j}-revisions.csv.gz")
    check(raw and all(a["sites"]==4 and 0<=a["kind"]<=3 for a in raw),"incomplete storage probe")
    events=v.parse(path/(j+"-visit.csv.gz"))
    controls=[e for e in events if e["event"]=="order"]
    slots={e["step"]:e for e in tables["window"] if e["job"]==j}
    seq=Counter()
    for r in raw:
        if r["kind"]==1:seq[r["x"]]+=1
        check(r["version"]==seq[r["x"]],"write version")
    for a,b in zip(controls,controls[1:]):
        x=a["x"]
        if not x:continue
        w=slots[a["step"]]
        seen=[r for r in raw if r["x"]==x and a["ns"]<=r["ns"]<b["ns"]]
        ix=[r for r in seen if r["kind"] in (0,3)]
        dec=[r for r in seen if r["kind"]==2]
        writes=[r for r in raw if r["x"]==x and r["kind"]==1 and r["ns"]<a["ns"]]
        unload=[e for e in events if e["x"]==x and e["event"]=="unload" and e["ns"]<a["ns"]]
        frame=[f for f in tables["frame"] if f["job"]==j and f["x"]==x and a["ns"]<=f["sent"]<b["ns"]]
        op=ix[0] if ix else {}
        tables["chain"].append(dict(job=j,x=x,step=w["step"],phase=w["phase"],dwell=w["dwell"],
            revisit=w["revisit"],unloaded=w["unloaded"],prev_unload=unload[-1]["ns"] if unload else -1,
            prev_commit=writes[-1]["ns"] if writes else -1,at=a["ns"],reads=len(ix),built=len(dec),
            read_at=op.get("ns",-1),decode_at=dec[0]["ns"] if dec else -1,
            **{k:op.get(k,-1) for k in ("kind","version","previous","update","match","equal","sections")},
            full=w["full_ns"],send=w["send_ns"],applied=w["timely"],joint=w["joint"],
            mask=frame[0]["mask"] if frame else -1))
    for w in range(7):
        for kind in range(4):
            group=[r for r in raw if (min((r["step"]-1)//128,6) if r["step"] else 6)==w and r["kind"]==kind]
            tables["storage"].append(dict(job=j,phase=w,kind=kind,n=len(group),present=sum(r["bytes"]>0 for r in group),
                comparable=sum(r["equal"]>=0 for r in group),same=sum(r["equal"]==1 for r in group),
                sections=sum(r["sections"]==1 for r in group),latest=sum(r["match"]==1 for r in group),
                older=sum(r["match"]==0 for r in group),cost=sum(r["cost"] for r in group),
                peak=max((r["cost"] for r in group),default=0),bytes=sum(r["bytes"] for r in group)))


def summarize(tables,jobs,root):
    window.aggregate(tables,{j:[j] for j in jobs})
    for j in jobs:
        groups=defaultdict(list)
        for row in tables["window"]:
            if row["job"]==j:groups[row["dwell"],row["revisit"]].append(row)
        for (dwell,gap),items in sorted(groups.items()):
            tables["gap"].append(dict(job=j,dwell=dwell,gap=gap,n=len(items),
                **{k:sum(r[k] for r in items) for k in ("unloaded","timely","joint","get_ns")},
                **{k:sum(r[k]>=0 for r in items) for k in ("full","send","sim")},
                safe=sum(r["joint"] and int(r["margin"])>5000000 for r in items)))
    active=prev.work_windows(tables,root,jobs)
    with patch.object(prev.d,"JOBS",jobs):prev.boundaries(tables,root,active)
    for j in jobs:
        for phase in [-1,*range(6)]:
            sample=[r for i,r in enumerate(active[j]) if phase==-1 or i//128==phase]
            tables["pressure"].append(dict(job=j,phase=phase,**prev.metrics(sample)))


def rebuild(root,out,runner,names,gate,audit):
    files=[*prev.extras(runner.JOBS),*(f"{j}-{key}" for j in runner.JOBS for key in
                                      ("view.csv","lap.csv.gz",*names))]
    def inspect(tables,j,path,result):
        prev.survey.laps(tables,j,path,detail=False,active=gate(j))
        audit(tables,j,path)
    with patch.object(v,"trace",trace),patch.object(v,"cadence",cadence):
        v.report(root,out,runner,lambda _:[],files,inspect)
    tables=defaultdict(list)
    for key in ("window",):
        for r in rows(out/(key+".csv")):
            tables[key].append({k:int(x) if k!="job" and x else x for k,x in r.items()})
    summarize(tables,runner.JOBS,root)
    write(tables,out)


def report(root,out):
    rebuild(root,out,d,["revisions.csv.gz"],d.old.active,revisions)


if __name__=="__main__":cli(report)
