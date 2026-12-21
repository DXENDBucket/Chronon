"""Match original full replacements and player packets by stream order, not wall-clock proximity."""
from collections import Counter,defaultdict
from pathlib import Path
from contact275_report import client,items,GRAVITY
from revision290_report import v,check,rows,read,write,cli
from service272_report import resolve


def frames(events,received):
    visit=0
    outbound=[]
    location=0
    for e in events:
        if e["event"]=="applied":
            visit+=1
            location=e["x"]
        if e["event"]=="send" and e["x"]:
            outbound.append((visit,location,e))
    actual=[r for r in received if r["x"]]
    check(visit==248 and len(outbound)==len(actual),"stream cardinality")
    for n,((visit,location,e),r) in enumerate(zip(outbound,actual),1):
        check(e["x"]==r["x"] and not r["z"],"stream order")
        yield dict(serial=n,visit=visit,location=location,x=e["x"],step=e["step"],
                   sent=e["ns"],accepted=r["accepted"],epoch=r["epoch"])


def expected(frame,seen):
    i=frame["visit"]
    if not frame["accepted"] or frame["x"]!=frame["location"] or i in seen or not 1<=i<=15 or i==8:return 0
    seen.add(i)
    return 3+(i>8)


def history(t,j,path,label):
    events=v.parse(path/f"{j}-visit.csv.gz")
    trace=client(path/f"{j}-contact.csv.gz")
    packets=items(events,"packet")
    controls=items(events,"order")
    issued=items(events,"position")
    vert=resolve(events)
    slots=list(frames(events,read(path/f"{j}-receive.csv.gz")))
    seen=set()
    original=Counter()
    planned=[]
    for f in slots:
        x=f["x"]
        z=expected(f,seen)
        old=0
        if f["accepted"] and original[x]<2:
            old=3+original[x]
            original[x]+=1
            planned.append((x,old,f["visit"]))
        t["replay"].append(dict(job=label,**f,legacy=old,one=z))
    clicks=rows(path/f"{j}-actions.csv")
    check(len(packets)==len(clicks)==len(planned)==14,"actions")
    for (x,z,i),p,a in zip(planned,packets,clicks):
        check(x==p["x"]==int(a["x"]) and z==int(a["z"]),"driver")
        t["input"].append(dict(job=label,x=x,z=z,visit=i,wanted=x//32+8*(z-3),
                               seq=p["b"],server_x=p["a"]/2,step=p["step"]))
    for i in range(7):
        cmd,stop=controls[i:i+2]
        x=cmd["x"]
        c=[e for e in trace if e["x"]==x]
        line=[e for e in events if e["x"]==x and cmd["ns"]<=e["ns"]<stop["ns"]]
        click=items(c,"use")
        # After an exit, a late packet may target a different visit. Keep that case separate.
        q=next(p for p in packets if p["x"]==x)
        u=next((r for r in click if r["value"]==q["b"]),None)
        needed=q["c"]
        ack=next((e for e in items(events,"ack") if e["b"]==needed),None)
        accept=next((e for e in items(trace,"accept") if e["id"]==needed),None)
        position=next((e for e in issued if e["a"]==needed),None)
        after=next(e for e in items(events,"handled") if e["ns"]>=q["ns"])
        success=any(q["ns"]<=e["ns"]<=after["ns"] for e in items(events,"placed"))
        if u and accept and ack:
            check((accept["ns"]<u["ns"])==(ack["ns"]<q["ns"]),"inverted stream")
        if success:check(ack and ack["ns"]<q["ns"],"unconfirmed")
        falls=[]
        for a,b in zip(items(c,"enter"),items(c,"leave"),strict=True):
            if a["y"]==-60 and a["value"]==GRAVITY and b["y"]<a["y"]:
                check(any(a["ns"]<=e["ns"]<=b["ns"] and e["value"]==0 for e in items(c,"collision")),"support")
                falls.append(b)
        chances=items(line,"chance")
        sent=items(line,"send")
        fall=falls[0]["epoch"]-cmd["epoch"] if falls else -1
        at=chances[0]["ns"]-cmd["ns"] if chances else -1
        to=sent[0]["ns"]-cmd["ns"] if sent else -1
        t["race"].append(dict(job=label,x=x,step=cmd["step"],seq=q["b"],client=u["id"] if u else -1,
            needed=needed,collision=int((x,needed) in vert),falls=len(falls),fall=fall,available=at,send=to,
            window=int(at>=0 and chances[0]["c"]%100==0 and at+5000000<fall<to-5000000),
            correction=position["ns"]-cmd["ns"] if position else -1,packet=q["ns"]-cmd["ns"],
            confirm=ack["ns"]-cmd["ns"] if ack else -1,handled=after["ns"]-cmd["ns"],
            gap=accept["ns"]-u["ns"] if accept and u else "",built=int(success)))
    if j=="3BM":
        for a in trace:
            if a["x"]==64 and a["tick"]<=20:t["client"].append(a)
        for e in events:
            if e["x"]==64 and 145<=e["step"]<161 and e["event"] in (
                "position","applied","ack","fast","vertical","chance","send","packet","awaiting","handled"):
                t["server"].append(e)


def report(root,out):
    p=root.parent/"304"
    t=defaultdict(list)
    for k in "601324589":history(t,k+"BM",p/"runs",k+"BM")
    history(t,"8BM",p/"repeat/runs","repeat")
    write(t,out)


if __name__=="__main__":cli(report)
