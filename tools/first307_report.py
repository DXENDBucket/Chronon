"""Audit visit ownership, action numbering and packet service across both real connections."""
from collections import defaultdict,Counter
from unittest.mock import patch
from pathlib import Path
import first307_runs as d
import revision290_report as core
import release297_report as prev
import span300_report as span
from use306_report import frames,expected,items,resolve
from revision290_report import v,window,read,rows,check,write,cli,mask,inventory,packet
from contact275_report import client,GRAVITY
from cell303_report import evidence
import feedback307

FAMILIES={"ordinary":prev.old.PAIRS[:3],"holes":prev.old.PAIRS[3:4],"slow":prev.old.PAIRS[4:]}


def flight(t,j,events):
    posted={e["a"]:e for e in items(events,"posted")}
    started=items(events,"runPacket")
    seen=set()
    for b in started:
        k=b["a"]
        a=posted.get(k)
        if not a:
            check(k==-1 and b["x"]==3,"missing enqueue")
            continue
        check(k not in seen and (b["x"],b["b"],b["c"])==(a["x"],a["b"],a["c"])
            and a["ns"]<=b["ns"],"packet identity")
        seen.add(k)
        t["flight"].append(dict(job=j,serial=k,kind=b["x"],value=b["b"],start=a["ns"],step=b["step"],
            main=b["ns"],wait=b["ns"]-a["ns"]))
    check(all(a["step"]>=399 for k,a in posted.items() if k not in seen),"undelivered packet")


def actions(t,j,path,events):
    schedule={i:3+int(i>8) for i in range(1,16) if i!=8}
    scheduled_actions(t,j,path,events,schedule,expected)


def scheduled_actions(t,j,path,events,schedule,trigger):
    """The client and the audit derive each allowed click independently from its visit."""
    bricks=len(schedule)
    flight(t,j,events)
    remote=list(frames(events,read(path/f"{j}-receive.csv.gz")))
    views=rows(path/f"{j}-view.csv")
    log=v.parse(path/f"{j}-intent.csv.gz")
    orders=items(events,"order")
    positions=items(log,"position")
    check(len(orders)==248 and all(a["ns"]<=b["ns"] for a,b in zip(log,log[1:])),"log order")
    server=items(events,"position")
    check([(p["x"],p["position"]) for p in positions]==[(p["x"],p["a"]) for p in server],"position identity")
    check([(p["visit"],p["x"]) for i,p in enumerate(positions) if i==0 or positions[i-1]["visit"]!=p["visit"]]==
          [(i+1,p["x"]) for i,p in enumerate(orders)],"visit identity")
    check([(e["position"],e["value"]) for e in items(log,"accept")]==
          [(p["position"],p["position"]) for p in positions],"ack issue")
    accepted=[r for r in remote if r["accepted"]]
    replace=items(log,"replace")
    faces=items(events,"face")
    seen=set()
    used={}
    for n,(e,f,w) in enumerate(zip(accepted,replace,views,strict=True),1):
        z=trigger(e,seen)
        check((f["visit"],f["x"],f["value"],f["serial"])==(e["visit"],e["x"],z,n),"wrong replacement")
        prior=sum(1<<(r["a"]-3) for r in faces if r["x"]==e["x"] and r["ns"]<e["sent"])
        check(int(w["x"])==e["x"] and int(w["epoch"])>=e["epoch"] and int(w["mask"])==prior,"stale edit")
        t["frame"].append(dict(job=j,**e,mask=prior,trigger=z))
        if z:used[e["visit"]]=(e,f)
    packets=items(events,"packet")
    outgoing=items(log,"use")
    clicks=rows(path/f"{j}-actions.csv")
    check(len(used)==len(outgoing)==len(clicks)==len(packets)==len({q["b"] for q in packets}),"unique click")
    check([e["a"] for e in items(events,"equipped")]==[bricks],"paid")
    stream=iter(zip(packets,outgoing,clicks))
    built=0
    state=defaultdict(int)
    corrections=resolve(events)
    observed=[r for r in t["flight"] if r["job"]==j]
    check(used.keys()<=schedule.keys(),"unscheduled replacement")
    for i,z in sorted(schedule.items()):
        cmd,stop=orders[i-1:i+1]
        x=cmd["x"]
        now=cmd["ns"]
        row=dict(job=j,x=x,z=z,step=cmd["step"],visit=i,exit=stop["ns"]-now)
        if i not in used:
            t["action"].append(dict(**row,status="missing",saved=0,apply=-1,predicted=-1,client_x=-1,
                server_x=-1,seq=-1,number=-1,ack=-1,packet=-1,handled=-1,use=-1))
            continue
        frame,r=used[i]
        p,o,c=next(stream)
        check((i,x,z,p["b"],r["serial"])==(o["visit"],o["x"],r["value"],o["value"],o["serial"])
              and (x,z)==(int(c["x"]),int(c["z"])) and p["x"]==x and
              float(c["px"])==x*16+10.5 and frame["epoch"]<=int(c["began"])<=int(c["call"])<=int(c["end"]),"intent")
        cut=next(e["ns"] for e in events if e["event"]=="handled" and e["ns"]>=p["ns"])
        chain=[e for e in events if p["ns"]<=e["ns"]<=cut and e["event"] in packet.KEYS]
        status=packet.classify([(e["event"],e["a"]) for e in chain])
        success=status=="use"
        ack=next((e for e in items(events,"ack") if e["b"]==p["c"]),None)
        after=lambda e:e["ns"]-now if e else -1
        placed=None
        if status=="awaiting":check(not ack or ack["ns"]>=cut,"pending")
        if success:
            face,=[e for e in faces if p["ns"]<=e["ns"]<=cut]
            placed,=[e for e in chain if e["event"]=="placed"]
            built+=1
            check(ack and ack["ns"]<p["ns"] and p["a"]==32*x+21 and
                  face["x"]==x and face["a"]==z and placed["a"]==x*32+21 and
                  placed["b"]==bricks-built and placed["c"] in (0,2),"invalid effect")
            state[x]|=1<<(z-3)
        t["action"].append(dict(**row,status=status,saved=int(success),apply=frame["epoch"]-cmd["epoch"],
            predicted=c["result"],client_x=c["px"],server_x=p["a"]/2,seq=p["b"],number=p["c"],
            ack=after(ack),packet=after(p),handled=cut-now,use=after(placed)))
        issued=next((e for e in items(log,"accept") if e["value"]==p["c"]),None)
        def find(kind,value):
            matches=[a for a in observed if a["kind"]==kind and a["value"]==value]
            check(len(matches)<=1,"wire identity")
            return matches[0] if matches else None
        offer=find(2,p["b"])
        reply=find(1,p["c"])
        if p["step"]<400:check(offer and offer["main"]<=p["ns"],"no use handoff")
        if offer and reply and issued:
            check((issued["ns"]<o["ns"])==(reply["start"]<offer["start"])==
                  (reply["main"]<offer["main"]),"reordered handoff")
        def delta(k):return reply[k]-offer[k] if offer and reply else ""
        t["order"].append(dict(job=j,visit=i,x=x,z=z,status=status,seq=p["b"],current=o["position"],
            required=p["c"],collision=int((x,p["c"]) in corrections),
            client_delta=issued["ns"]-o["ns"] if issued else "",post_delta=delta("start"),main_delta=delta("main"),
            use_wait=offer["wait"] if offer else "",ack_wait=reply["wait"] if reply else "",
            posted_before_exit=int(bool(offer and reply and reply["start"]<cut)),
            both_before=int(bool(offer and reply and max(offer["start"],reply["start"])<min(offer["main"],reply["main"])))))
    left=sum(inventory((path/f"{j}-player{i}.bin").read_bytes()) for i in range(2))
    for i in range(1,8):
        m=mask((path/f"{j}-site{i}.bin").read_bytes(),set(schedule.values()))
        check(m==state[32*i],"world mismatch")
        t["site"].append(dict(job=j,x=32*i,mask=m))
    check(left+built==bricks and len(faces)==built,"conservation")
    t["bricks"].append(dict(job=j,built=built,left=left,frames=len(views),attempts=len(used)))

def movement(t,j,path):
    trace=client(path/f"{j}-contact.csv.gz")
    for x in range(32,225,32):
        r=[e for e in trace if e["x"]==x]
        check(r and r[0]["event"]=="position" and not items(r,"layer"),"position")
        a,=[e for e in t["action"] if e["job"]==j and e["x"]==x and e["z"]==3]
        use=items(r,"use")
        check([e["value"] for e in use]==([] if a["seq"]<0 else [a["seq"]]),"contact click")
        falls=[]
        stands=[]
        for left,right in zip(items(r,"enter"),items(r,"leave"),strict=True):
            check(left["tick"]==right["tick"] and left["ns"]<=right["ns"],"input order")
            if left["y"]!=-60 or left["value"]!=GRAVITY:continue
            if right["y"]<left["y"]:falls.append(right)
            elif right["y"]==left["y"] and any(left["ns"]<=m["ns"]<=right["ns"] for m in items(r,"material")):
                stands.append(right)
        t["foot"].append(dict(job=j,x=x,status=a["status"],positions=len(items(r,"position")),
            falls=len(falls),stands=len(stands),stand_ns=stands[0]["ns"]-r[0]["ns"] if stands else -1,
            before=int(bool(use and stands and stands[0]["ns"]<use[0]["ns"])),
            y_min=min([e["y"] for e in items(r,"leave")]+[-60])))


def handoffs(t,j,events):
    pending={}
    batch=None
    # posted is entry to the handler BEFORE the thread check. It bounds, but does not equal, queue time.
    motion=None
    collision=None
    corrections={}
    for e in events:
        k=e["event"]
        if k=="extra":
            check(batch is None,"nested batch")
            batch=dict(job=j,x=e["x"],sender=e["b"],start=e["ns"],take=-1,send=-1)
        if batch is not None:
            if k=="take":
                check(e["c"]==1 and (e["x"],e["a"],e["b"])==(batch["x"],0,batch["sender"])
                      and batch["take"]<0,"not the centre")
                batch["take"]=e["ns"]
            if k=="send":
                check(e["x"]==batch["x"] and batch["send"]<0,"not the centre packet")
                batch["send"]=e["ns"]
            if k=="finish":
                check(e["b"]==batch["sender"] and batch["start"]<=batch["take"]<=batch["send"]<=e["ns"],
                      "extra pass order")
                t["single"].append(dict(**batch,end=e["ns"],elapsed=e["ns"]-batch["start"]))
                batch=None
        if k=="posted":pending[e["a"]]=e
        if k=="runPacket":motion=e if e["x"]==3 else None
        if k=="vertical" and 120<=e["step"]<=400:
            check(motion is not None and motion["b"]==1 and motion["c"]==e["a"] and collision is None,
                  "motion cause")
            collision=e
        if k=="position" and collision is not None:
            check(e["x"]==collision["x"] and motion is not None,"position cause")
            start=pending[motion["a"]]
            corrections[e["a"]]=(start["ns"],motion["ns"],e["ns"])
            collision=motion=None
    check(batch is None and collision is None,"unclosed service")
    check(len([r for r in t["single"] if r["job"]==j])==len(items(events,"extra")),"batch coverage")
    frame_by_visit={r["visit"]:r for r in t["frame"] if r["job"]==j and r["trigger"]}
    for a in t["order"]:
        if a["job"]!=j:continue
        f=frame_by_visit[a["visit"]]
        effect=corrections.get(a["required"])
        if not effect:continue
        start,main,change=effect
        send=f["sent"]
        t["race"].append(dict(job=j,visit=a["visit"],x=a["x"],z=a["z"],seq=a["seq"],
            number=a["required"],status=a["status"],send=send,posted=start,main=main,change=change,
            wait=main-start,lag=change-send,stage="before" if change<=send else
                "inside" if main<=send else "ready" if start<=send else "later",
            client_delta=a["client_delta"],post_delta=a["post_delta"],main_delta=a["main_delta"]))


def inspect(t,j,path):
    evidence_rows=list(v.p.records(path/f"{j}-holes.csv.gz"))
    if j[0] in "67":t["proof"].append(dict(job=j,**evidence(evidence_rows,"E")))
    else:check(not evidence_rows,"ordinary scan")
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
    check([r["x"] for r in lag]==([r["x"] for r in replacements if r["visit"]>15] if j[0] in "89" else [])
          and all(r["end"]-r["start"]>=75000000 for r in lag),"pressure")
    end=items(events,"order")[-1]["epoch"]
    check(replacements[-1]["epoch"]<=events[-1]["epoch"],"no drain")
    t["receiver"].append(dict(job=j,lagged=len(lag),sleep=sum(r["end"]-r["start"] for r in lag),
        n=len(replacements),rejected=sum(not r["accepted"] for r in replacements),
        late=sum(r["epoch"]>=end for r in replacements),spill=max(0,replacements[-1]["epoch"]-end),
        offered=len(chances),resumed=len(passes),empty=0,chunks=len(passes),peak=int(bool(passes))))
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


def summary(out):
    t=defaultdict(list)
    data={k:rows(out/(k+".csv")) for k in ("first","bricks","order","race","single","frame","pass","echo")}
    for group,pairs in FAMILIES.items():
        for arm,jobs in enumerate(zip(*pairs)):
            def take(name):return [r for r in data[name] if r["job"] in jobs]
            for cycle in (1,2):
                first=[r for r in take("first") if int(r["cycle"])==cycle]
                order=[r for r in take("order") if int(r["z"])==cycle+2]
                race=[r for r in take("race") if int(r["z"])==cycle+2]
                check(len(first)==7*len(jobs),"attempt count")
                result=dict(group=group,arm=arm,cycle=cycle,n=len(first),attempts=len(order),
                    built=sum(int(r["saved"]) for r in first),before=sum(int(r["extra"])==1 for r in first),
                    waits=sum(r["status"]=="awaiting" for r in order),collision=len(race),
                    both=sum(r["status"]=="awaiting" and int(r["both_before"]) for r in order),
                    sent_first=sum(r["status"]=="awaiting" and r["client_delta"]!="" and int(r["client_delta"])>0 for r in order),
                    together=sum(int(r["joint"]) for r in first),sync=sum(int(r["sync"]) for r in first))
                for k in ("before","inside","ready","later"):
                    part=[r for r in race if r["stage"]==k]
                    result["motion_"+k]=len(part)
                    result["fail_"+k]=sum(r["status"]=="awaiting" for r in part)
                for source,keys in [(first,"available send applied stand use service_gap"),(order,"use_wait ack_wait")]:
                    for k in keys.split():
                        positive=[int(r[k]) for r in source if r[k]!="" and int(r[k])>=0]
                        result[k+"_n"]=len(positive)
                        result[k+"_p50"]=prev.old.q(positive,.5)
                        result[k+"_p95"]=prev.old.q(positive,.95)
                t["outcome"].append(result)
            extra=take("single")
            check(bool(extra)==bool(arm),"experiment assignment")
            times=[int(a["elapsed"]) for a in extra]
            passes=take("pass")
            normal=[a for a in passes if a["extra"]=="0" and a["player"]=="away" and int(a["step"])<=768]
            counts=Counter((r["job"],r["visit"]) for r in take("frame"))
            t["service"].append(dict(group=group,arm=arm,n=len(times),elapsed=sum(times),
               p50=prev.old.q(times,.5),p95=prev.old.q(times,.95),maximum=max(times,default=-1),
               blocked=sum(int(v["blocked"]) for v in normal),normal_sent=sum(int(v["sent"]) for v in normal),
               unacked=max(int(v["unacked"]) for v in normal),repeats=sum(n-1 for n in counts.values()),
               replies=len(take("echo")),frames=len(take("frame"))))
    write(t,out)


def report(root,out):
    with patch.object(core,"actions",actions):
        prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz","intent.csv.gz"],inspect)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    summary(out)


if __name__=="__main__":cli(report)
