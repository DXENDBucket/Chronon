"""Compare a live cumulative feedback signal with client event order and time intervals."""
from collections import defaultdict,Counter
from unittest.mock import patch
from pathlib import Path
import progress310_slow
import json
import progress310_runs as d
import first307_report as first
import batch310
from first307_report import (prev,core,v,span,items,actions,check,window,read,handoffs,
                             movement,frames,feedback307,cli,write)

FAMILIES={"ordinary":prev.old.PAIRS[:3],"slow":prev.old.PAIRS[3:]}


def retain(latest,number,actual,previous):
    check(0<number<=latest,"unknown position")
    return actual if latest-number<64 else previous


def progress(t,j,path,events):
    positions={}
    remote=0
    confirmed=current=echo=0
    pings={}
    who,={e["b"] for e in events if e["event"]=="regular" and e["x"]>0}
    samples=iter([r for r in t["feedback"] if r["job"]==j])
    measured=None
    log=v.parse(path/f"{j}-intent.csv.gz")
    issued=items(log,"accept")
    accepted=items(events,"receipt")
    check([r["value"] for r in issued]==[e["x"] for e in accepted]==
          [e["a"] for e in items(events,"position")],"connection order")
    actual=iter(issued)
    latest=0
    for e in events:
        k=e["event"]
        if k=="position":
            check(e["a"]>0 and (not latest or e["a"]==latest+1),"position sequence")
            latest=e["a"]
            positions[e["a"]]=remote
        if k=="send" and e["x"]:remote+=1
        if k=="receipt":
            # The client can process a reply after its slot was overwritten. Verify both truths.
            number=e["x"]
            check(next(actual)["serial"]==positions[number],"client centre count")
            confirmed=retain(latest,number,positions[number],confirmed)
            check((e["a"],e["b"],e["c"])==(remote,confirmed,remote-confirmed),"raw ack")
        if k=="ack" and e["b"] in positions:current=positions[e["b"]]
        if k=="ping" and e["x"]==1:pings[e["a"]]=remote
        if k=="pong" and e["x"]==1:echo=pings[e["a"]]
        if k=="frontier" and e["x"]==who:
            check(measured is None and (e["a"],e["b"],e["c"])==(remote,confirmed,remote-confirmed),"counter")
            measured=e
        if k in ("regular","extra") and e["b"]==who:
            check(measured and e["ns"]>=measured["ns"],"sample location")
            if 129<=e["step"]<=768:
                r=next(samples)
                check(r["ns"]==e["ns"] and r["low"]<=measured["c"],"progress overclaim")
                t["progress"].append(dict(**r,remote=remote,raw=measured["c"],valid=remote-current,
                   echo=remote-echo,best=remote-max(confirmed,echo),overhead=e["ns"]-measured["ns"]))
            measured=None
    check(measured is None and next(samples,None) is None and confirmed==remote,"progress drain")
    t["acknowledged"].append(dict(job=j,received=len(accepted),effective=len(items(events,"ack")),
                                 centres=remote,confirmed=confirmed))
    line=[r for r in t["progress"] if r["job"]==j]
    for stage,part in [("all",line),("last",[r for r in line if r["step"]>=641])]:
        for source in ("unacked","raw","valid","echo","best"):
            t["quality"].append(evaluate(j,stage,part,source))


def evaluate(j,stage,part,source):
    busy=[r for r in part if r["low"]>=2]
    clear=[r for r in part if r["high"]==0]
    return dict(job=j,stage=stage,source=source,n=len(part),busy=len(busy),clear=len(clear),
           silent=sum(r[source]==0 for r in busy),miss=sum(r[source]<2 for r in busy),
           below=sum(r[source]<r["low"] for r in part),false=sum(r[source]>=2 for r in clear),
           stale=sum(r[source]>0 for r in clear),peak=max(r["low"] for r in part),
           estimate=max(r[source] for r in part),last=part[-1]["low"],value=part[-1][source])


def trace(t,j,path,events):
    points=v.parse(path/f"{j}-transit.csv.gz")
    if not d.detailed(j):
        check(not points,"detail disabled")
        return
    packets=[e for e in events if e["event"]=="send" and e["x"]]
    frames=[r for r in t["frame"] if r["job"]==j]
    ids=("wire","main","enter","replaced","view")
    ordered=[items(points,k) for k in ids]
    batches=items(points,"batch")
    check(batches and len({r["thread"] for r in ordered[0]+batches})==1,"net thread")
    check(len({r["thread"] for rows in ordered[1:] for r in rows})==1,"client thread")
    mapping={e["id"]:e for e in t["batch"] if e["job"]==j}
    for i,(packet,f,*marks) in enumerate(zip(packets,frames,*ordered,strict=True),1):
        check(all((r["id"],r["x"])==(i,packet["x"]) for r in marks),"identity")
        w,m,a,r,b=marks
        batch=next(e for e in batches if e["id"]>=i)
        check(w["thread"]!=m["thread"] and w["ns"]<=m["ns"]<=a["ns"]<=r["ns"]<=b["ns"]
              and r["epoch"]>=f["epoch"]>=a["epoch"] and batch["ns"]>=w["ns"],"thread order")
        t["transit"].append(dict(job=j,id=i,step=packet["step"],x=packet["x"],visit=f["visit"],
            extra=mapping[i]["extra"],after_batch=m["ns"]-batch["ns"],
            wire=w["epoch"]-packet["epoch"],handoff=m["ns"]-w["ns"],before=a["ns"]-m["ns"],
            replace=r["ns"]-a["ns"],view=b["ns"]-r["ns"],log=r["cost"]+b["cost"],
            wall=f["epoch"]-packet["epoch"],ahead=int(batch["ns"]<m["ns"]),
            network=w["ns"],game=m["ns"],done=b["ns"],cpu=m["cpu"],process=m["process"]))
    group=[r for r in t["transit"] if r["job"]==j]
    for a,b in zip(group,group[1:]):
        t["between"].append(dict(job=j,start=a["step"],end=b["step"],serial=b["id"],
             wire=b["network"]-a["network"],game=b["game"]-a["game"],
             cpu=b["cpu"]-a["cpu"],process=b["process"]-a["process"],queue=b["handoff"]-a["handoff"]))
    q=prev.old.q
    detail=dict(job=j,n=len(group),ahead=sum(r["ahead"] for r in group))
    for k in ("wire","handoff","before","replace","log","wall"):
        times=[r[k] for r in group]
        for label,pct in (("p50",.5),("p95",.95),("max",1)):detail[k+"_"+label]=q(times,pct)
        detail[k+"_sum"]=sum(times)
    t["bounds"].append(detail)
    for mode in (0,1):
        part=[a for a in group if a["extra"]==mode]
        if not part:continue
        result=dict(job=j,extra=mode,n=len(part),slow=sum(r["wire"]>40000000 for r in part),
                    ahead=sum(r["ahead"] for r in part))
        for label in ("wire","handoff","after_batch","before","replace","log","wall"):
            times=[a[label] for a in part]
            for key,p in (("p50",.5),("p95",.95),("max",1)):result[label+"_"+key]=q(times,p)
        t["source"].append(result)


def inspect(t,j,path):
    evidence_rows=list(v.p.records(path/f"{j}-holes.csv.gz"))
    check(not evidence_rows,"ordinary scan")
    events=v.parse(path/f"{j}-visit.csv.gz")
    for who,role in enumerate(("home","away")):
        sent=[e for e in items(events,"ping") if e["x"]==who]
        reply=[e for e in items(events,"pong") if e["x"]==who]
        check([a["step"] for a in sent]==list(range(8,769,8)),"missing probes")
        for a,b in zip(sent,reply,strict=True):
            check(a["a"]==b["a"] and a["ns"]<=b["ns"],"echo order")
            t["echo"].append(dict(job=j,player=role,step=a["step"],reply=b["step"],
                ns=b["ns"]-a["ns"],token=a["a"]))
    active=prev.d.active(j)
    with patch.object(prev.old.old,"movement",movement):
        prev.old.old.inspect(t,j,path,active)
    prev.verify(t,j,path,active)
    handoffs(t,j,events)
    feedback307.audit(t,j,events)
    passes=[a for a in t["pass"] if a["job"]==j and a["extra"]]
    chances=[e for e in items(events,"chance") if e["c"]%100==0 and e["step"]<=768]
    for a,b in zip(passes,chances if active else [],strict=True):
        check(a["player"]=="away" and a["x"]==b["x"] and a["sent"]==1 and b["ns"]<=a["ns"],"extra pass")
    lag=read(path/f"{j}-lag.csv.gz")
    replacements=list(frames(events,read(path/f"{j}-receive.csv.gz")))
    check([r["x"] for r in lag]==([r["x"] for r in replacements if r["visit"]>15] if d.slow(j) else [])
          and all(r["end"]-r["start"]>=75000000 for r in lag),"pressure")
    end=items(events,"order")[-1]["epoch"]
    check(replacements[-1]["epoch"]<=events[-1]["epoch"],"no drain")
    t["receiver"].append(dict(job=j,lagged=len(lag),sleep=sum(r["end"]-r["start"] for r in lag),
        n=len(replacements),rejected=sum(not r["accepted"] for r in replacements),
        late=sum(r["epoch"]>=end for r in replacements),spill=max(0,replacements[-1]["epoch"]-end),
        offered=len(chances),resumed=len(passes),empty=0,chunks=len(passes),peak=int(bool(passes))))
    batch310.audit(t,310,j,events,replacements)
    progress(t,j,path,events)
    trace(t,j,path,events)
    span.spans(t,j,path)
    for s in t["span"]:
        if s["job"]!=j:continue
        a,=[r for r in t["action"] if r["job"]==j and r["step"]==s["tick"]-1]
        p,=[r for r in t["path"] if r["job"]==j and r["step"]==a["step"]]
        foot,=[r for r in t["foot"] if r["job"]==j and r["x"]==a["x"]]
        check(s["x"]==a["x"]==p["x"] and p["use"]==a["use"],"wrong residence")
        t["first"].append(dict(**s,applied=a["apply"],needed=a["ack"],saved=a["saved"],use=a["use"],
            status=a["status"],processed=a["handled"],stand=foot["stand_ns"] if s["cycle"]==1 else -1,
            timely=p["timely"],joint=p["joint"],extra=p["extra"],available=p["opportunity"]))


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["bricks"][0],t["receiver"][0],Counter((r["status"],r["both_before"]) for r in t["order"]),flush=True)
    print(t["acknowledged"][0],t["quality"][1],t["bounds"][:1],flush=True)


def report(root,out):
    check(json.loads((root/"extension.json").read_bytes())==
          dict(jobs=["8BM","9BM"],sources=progress310_slow.extra()),"310 slow trace sources")
    with patch.object(core,"actions",actions):
        prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz","intent.csv.gz","transit.csv.gz"],inspect)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    with patch.object(first,"FAMILIES",FAMILIES):first.summary(out)
    old=defaultdict(list)
    batch310.previous(old)
    for k,group in old.items():
        write({k:first.rows(out/(k+".csv"))+group},out)


if __name__=="__main__":cli(report)
