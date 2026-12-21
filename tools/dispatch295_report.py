"""Observe the two actual senders and reconstruct pending set membership, credit and deadlines."""
from collections import defaultdict,Counter
import struct
import dispatch295_runs as d
from revision290_report import rebuild,rows,write,check,cli,read,v
from contact275_report import client,GRAVITY


def fp(bits):
    return struct.unpack(">f",struct.pack(">i",bits))[0]


def round_float(x):
    return struct.unpack(">f",struct.pack(">f",x))[0]


def queues(tables,j,events,active):
    events=[e for e in events if e["event"] in {"offer","take","forget","regular","extra","finish","feedback","chance","tokens"}]
    pending=defaultdict(dict)
    balance={}
    in_pass={}
    regular={}
    history=defaultdict(list)
    moved={e["b"] for e in events if e["event"]=="regular" and e["x"]>=32}
    check(len(moved)==1,"missing travelling player")
    traveller,=moved
    for i,e in enumerate(events):
        key=e["event"]
        if key not in {"offer","take","forget","regular","extra","finish","feedback","chance"}:continue
        who=e["b"]
        q=pending[who]
        loc=e["x"],e["a"]
        now=e["ns"]
        detail=e["c"]
        line=history[who]
        if key in ("offer","take","forget"):
            if key=="offer":
                check(bool(detail)==(loc not in q),"offer result")
                if detail:q[loc]=now
            else:
                check(bool(detail)==(loc in q),"removal")
                if not detail:
                    check(key=="forget","absent send")
                    continue
                began=q.pop(loc)
                if key=="take":in_pass[who]["sent"]+=1
                line.append((key,e["step"],now,now-began,loc))
            continue
        if key=="chance":
            quota,rate,ack,cap=balance[who]
            why=1 if ack>=cap else 2 if quota<1 else 3 if regular[who]["blocked"] else 4 if regular[who]["spent"] else 0
            check(who==traveller and loc in q and detail%100==why and detail//100 in (6,7),"dispatch reason")
            e.update(balance=quota,ack=ack,cap=cap,queued=len(q))
            launched=active and why==0 and e["step"]<=768
            check((events[i+1]["event"]=="extra")==launched,"unexpected continuation")
            continue
        nxt=events[i+1]
        check(nxt["event"]=="tokens" and nxt["x"]==who and detail>>32==len(q),"set size or tokens")
        quota,rate,ack,cap=fp(nxt["a"]),fp(nxt["b"]),(detail>>16)&65535,detail&65535
        if key=="feedback":
            if who in balance:
                check(ack==balance[who][2]-1 and cap==10 and quota==(1 if not ack else balance[who][0]),"feedback accounting")
        elif key in ("regular","extra"):
            if who in balance:check((quota,rate,ack,cap)==balance[who],"silent credit")
            extra=key=="extra"
            check(who not in in_pass and 0<=ack<=cap and .009<=rate<=64,"batch start")
            if extra:
                check(events[i-1]["event"]=="chance" and events[i-1]["c"]%100==0,"premature")
            item=dict(job=j,player="away" if who==traveller else "home",step=e["step"],x=loc[0],z=loc[1],
                ns=now,extra=int(extra),queue=len(q),oldest=now-min(q.values(),default=now),
                rate=rate,credit=quota,unacked=ack,cap=cap,blocked=int(ack>=cap),sent=0)
            in_pass[who]=item
            if not extra:regular[who]=item
        else:
            batch=in_pass.pop(who)
            n=batch["sent"]
            a=batch["credit"]
            if not (batch["extra"] or batch["blocked"]):a=min(round_float(a+rate),max(1,rate))
            check(batch["queue"]-n==len(q) and n<=int(a) and round_float(a-n)==quota and
                  ack==batch["unacked"]+bool(n) and not (batch["blocked"] and n),"pass ledger")
            batch.update(spent=int(bool(n)),remainder=quota,after=len(q),duration=now-batch["ns"])
            if n:regular[who]["spent"]=1
            tables["pass"].append(batch.copy())
        balance[who]=quota,rate,ack,cap
    check(not in_pass and len(history)==2 and not any(pending.values()),"not drained")
    for who,line in history.items():
        player="away" if who==traveller else "home"
        schedule=[r for r in tables["pass"] if r["job"]==j and r["player"]==player]
        normal=[r for r in schedule if not r["extra"]]
        check(len(normal)>=1535 and balance[who][2]==0,"recovery pass")
        for phase in [-1,*range(12)]:
            def inside(t):return t<=768 if phase<0 else (t-1)//128==phase
            current=[r for r in schedule if inside(r["step"])]
            served=[r for r in line if inside(r[1]) and r[0]=="take"]
            lost=[r for r in line if inside(r[1]) and r[0]=="forget"]
            intervals=[b["ns"]-a["ns"] for a,b in zip(normal,normal[1:]) if inside(a["step"])]
            acks=[r["unacked"] for r in current]
            def waits(group):return [r[3] for r in group]
            check(sum(r["sent"] for r in current)==len(served),"accounted")
            tables["queue"].append(dict(job=j,player=player,phase=phase,slots=len(current),
                extra=sum(r["extra"] for r in current),nak=max(acks),blocked=sum(r["blocked"] for r in current),
                peak=max(r["queue"] for r in current),sent=len(served),lost=len(lost),wait=sum(waits(served)),
                longest=max(waits(served),default=0),cancel_age=max(waits(lost),default=0),
                pass_ns=sum(r["duration"] for r in current),gap=max(intervals),end=current[-1]["after"],
                neighbours=sum(not (r[4][0]%32==0 and r[4][1]==0) for r in served)))
    return traveller

def stages(tables,j,events,who):
    controls=[e for e in events if e["event"]=="order"]
    by=defaultdict(list)
    for e in events:by[e["x"]].append(e)
    actions={e["step"]:e for e in tables["action"] if e["job"]==j}
    windows={e["step"]:e for e in tables["window"] if e["job"]==j}
    periods=[r for r in tables["pass"] if r["job"]==j and r["player"]=="away"]
    for a,b in zip(controls,controls[1:]):
        t,x=a["step"],a["x"]
        if not x:continue
        data=windows[t]
        start=a["ns"]
        group=defaultdict(list)
        for e in by[x]:
            if start<=e["ns"]<b["ns"]:group[e["event"]].append(e)
        def first(k,which=lambda e:True):
            return next((e for e in group[k] if which(e)),None)
        def rel(e):return e["ns"]-start if e else -1
        def delta(left,right):return right["ns"]-left["ns"] if left and right else -1
        ring=group["ring"]
        tracked=first("tracked",lambda e:e["b"]==who)
        offer=first("offer",lambda e:e["b"]==who and e["a"]==0 and e["c"])
        test=first("chance")
        sent=first("send")
        take=first("take",lambda e:e["b"]==who and e["a"]==0)
        gate=first("syncGate")
        ready=first("sendable")
        ground=first("post")
        same=first("ring",lambda e:e["a"]==x and e["b"]==0)
        distinct={(e["a"],e["b"]) for e in ring}
        last=ring[-1] if len(distinct)==9 else None
        if data["phase"]==1:check(last and gate and ready and offer and sent and tracked,"cold transitions")
        if sent:
            check(take and offer and tracked and max(rel(offer),rel(tracked))<=rel(take)<=rel(sent),"unauthorized")
        check(bool(sent)==bool(take) and rel(sent)==data["send_ns"],"transport")
        if test:check(offer and rel(test)>=rel(offer),"unmarked opportunity")
        sweep=[v for v in periods if offer and offer["ns"]<=v["ns"]<(sent or b)["ns"]]
        chosen=sweep[-1] if sent else None
        if sent:check(chosen and not chosen["blocked"] and chosen["sent"]>0,"dispatch")
        ack=first("ack",lambda e:e["a"]==32*x+21)
        click=actions.get(t,{})
        age=delta(test,sent)
        tables["path"].append(dict(job=j,step=t,x=x,phase=data["phase"],dwell=data["dwell"],gap=data["revisit"],
            full=data["full_ns"],nring=len(distinct),last=rel(last),neighbour=delta(same,last),
            post=rel(ground),gate=gate["a"] if gate else -1,ready=rel(ready),tracking=rel(first("tracking")),
            tracked=rel(tracked),added=rel(offer),opportunity=rel(test),why=test["c"]%100 if test else -1,
            via=test["c"]//100 if test else -1,credit=test["balance"] if test else -1,
            queue=test["queued"] if test else -1,blocked=sum(v["blocked"] for v in sweep),
            first=sweep[0]["ns"]-start if sweep else -1,send=rel(sent),wait=age,
            extra=chosen["extra"] if chosen else -1,exit=data["elapsed"],ack=rel(ack),
            apply=(data["elapsed"]-data["margin"]) if data["accepted"] else -1,
            sim=data["sim_ns"],timely=data["timely"],joint=data["joint"],
            action=click.get("status",""),needed=click.get("ack",-1),use=click.get("use",-1)))
    for ph in [-1,*range(1,6)]:
        group=[e for e in tables["path"] if e["job"]==j and (ph<0 or e["phase"]==ph)]
        delay=[e["wait"] for e in group if e["why"]==0 and e["wait"]>=0]
        tables["opportunities"].append(dict(job=j,phase=ph,n=len(group),
            **{k:sum(e[k]>=0 for e in group) for k in ("full","last","ready","tracked","added","opportunity","send","apply","sim","ack")},
            **{k:sum(e["why"]==code for e in group) for code,k in enumerate(("idle","limit","shortage","earlier_limit","busy"))},
            wait_ns=sum(delay),longest=max(delay,default=0),extra=sum(e["extra"]==1 for e in group),
            blocked=sum(e["blocked"] for e in group),timely=sum(e["timely"] for e in group),joint=sum(e["joint"] for e in group)))


def movement(tables,j,path):
    positions=client(path/f"{j}-contact.csv.gz")
    for x in range(32,225,32):
        run=[a for a in positions if a["x"]==x]
        check(run[0]["event"]=="position" and not any(a["event"]=="layer" for a in run),"missing position")
        use,=[a for a in run if a["event"]=="use"]
        action,=[a for a in tables["action"] if a["job"]==j and a["x"]==x and a["z"]==3]
        check(int(use["value"])==action["seq"],"use sequence")
        inputs=[e for e in run if e["event"]=="enter"]
        outputs=[e for e in run if e["event"]=="leave"]
        check(len(inputs)==len(outputs),"movement span")
        falls=0
        stands=[]
        for begin,end in zip(inputs,outputs):
            check(begin["ns"]<=end["ns"] and begin["tick"]==end["tick"],"move")
            if begin["y"]!=-60 or begin["value"]!=GRAVITY:continue
            if end["y"]<begin["y"]:falls+=1
            elif end["y"]==begin["y"]:
                if any(e["event"]=="material" and begin["ns"]<=e["ns"]<=end["ns"] for e in run):
                    stands.append(end)
        tables["foot"].append(dict(job=j,x=x,status=action["status"],positions=sum(e["event"]=="position" for e in run),
            falls=falls,stands=len(stands),stand_ns=stands[0]["ns"]-run[0]["ns"] if stands else -1,
            before=int(bool(stands and stands[0]["ns"]<use["ns"])),y_min=min((e["y"] for e in outputs),default=-60)))


def inspect(tables,j,path,active):
    events=v.parse(path/f"{j}-visit.csv.gz")
    who=queues(tables,j,events,active)
    stages(tables,j,events,who)
    movement(tables,j,path)


def audit(tables,j,path):
    inspect(tables,j,path,False)


def report(root,out):
    rebuild(root,out,d,["contact.csv.gz"],d.prev.old.active,audit)


if __name__=="__main__":cli(report)
