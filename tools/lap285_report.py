"""Reconcile the real holder generation that closed with the ticket that won it."""
import gzip
from collections import defaultdict,Counter
import lap285_runs as d
import full243_report as upstream
from ground277_report import old,proofs,extras,check,cli,prior
from contact280_report import account,cases,rows
from flight283_report import work_windows


def add(r,k):return sum(v[k] for v in r)


def old_tail(tables,root):
    before=root.parent/"283"
    if not (before/"budget.csv").exists():before=d.EXP.parent/"283"
    for r in rows(before,"after"):
        j=r["job"]
        p,=[v for v in rows(before,"budget") if v["job"]==j and v["phase"]=="5"]
        sub=[v for v in rows(before,"tail") if v["job"]==j]
        check(len(sub)==6 and sum(int(s["alloc"]) for s in sub)==int(r["alloc"]),"old late")
        tables["prior"].append(dict(job=j,entries=p["submitted"],levels=p["unloading"],alloc=r["alloc"],
                                    last10=r["last10"],late_targets=r["tail_unloads"]))


def laps(tables,j,path,*,detail=True,active=False):
    a=old.prev.read(path/f"{j}-lap.csv.gz")
    cover=old.prev.read(path/f"{j}-cover.csv.gz")
    by=defaultdict(Counter)
    opened=Counter()
    inventory=defaultdict(dict)
    for v in a:
        world,t=v["world"],v["step"]
        check(-1<=t<=1537 and not v["disabled"] and v["sites"]==(16 if detail else 15),"hooks "+str(v))
        check(v["initial"]==opened[world] and v["initial"]+v["issued"]==v["open"]+v["removed"]+v["expired"]
              and v["polls"]==v["refused"]+v["removed"]+v["expired"]
              and v["pending"]==v["staged"]+v["removed"] and
              v["checked"]>=v["held"]+v["issued"] and v["refused"]>=v["gen"] and
              v["forced"]==max(0,v["queued"]-2000) and v["forced"]-v["polls"]==v["quota"]
              and v["queued"]<=v["issued"]+v["initial"] and v["remaining"]<=v["open"],"account "+str(v))
        opened[world]=v["open"]
        if v["marked"]:
            check(v["marked"]>=v["width"]+1 and v["marked"]<=v["polls"] and v["marked"]>=v["forced"]
                  and v["width"]>0 and v["cut"]==int(active),"boundary")
            tables["witness"].append(dict(job=j,**v))
        if v["cut"]:
            check(active and v["marked"]==v["polls"] and v["width"]==v["open"]==v["remaining"]
                  and not v["staged"] and v["quota"]<=0,"missed work")
        b=by[t]
        b.update(v)
        inventory[t][world]=(v["open"],v["staged"])
        b["open"]=sum(pair[0] for pair in inventory[t].values())
        b["staged"]=sum(pair[1] for pair in inventory[t].values())
        b["marks"]+=int(v["marked"]>0)
        if v["marked"]:b["extra"]+=v["polls"]-v["marked"]
    check(not any(opened.values()),"remaining after shutdown")
    check(all(set(inventory[t])==set(opened) for t in range(1,1537)),"missing process")
    for k,c in enumerate(cover,1):
        b=by[k]
        check(b["issued"]+b["refused"]==c["submitted"] and b["unload"]==c["unloading"],
              "crosscheck "+str((j,k,b["issued"],b["refused"],c["submitted"],b["unload"],c["unloading"])))
    for w in range(13):
        part=[by[t] for t in range(128*w+1,min(1538,128*w+129))]
        s=sum(part,Counter())
        tables["rotation"].append(dict(job=j,phase=w,
            **{k:s[k] for k in ("checked","held","issued","forced","polls","refused","gen","waiting",
               "expired","removed","saved","unload","marks","extra","post_ready","post_removed","post_saved","cut")},
            peak=max(b["open"] for b in part),last=part[-1]["open"],pending=part[-1]["staged"]))
    return by


def stream(source):
    with gzip.open(source,"rt",encoding="ascii") as f:
        keys=next(f).strip().split(",")
        for line in f:yield dict(zip(keys,map(int,line.split(",")),strict=True))


def tickets(tables,j,path,by):
    records=stream(path/f"{j}-ticket.csv.gz")
    sums=defaultdict(Counter)
    totals=defaultdict(Counter)
    groups=defaultdict(set)
    closes={}
    starts={}
    failures=defaultdict(Counter)
    for v in records:
        n,g,t=v["node"],v["generation"],v["step"]
        key=(n,g)
        check(0<g<=v["latest"] and v["start"]<=t and v["attempts"]==v["stale"]+v["present"]+v["end"] and
              v["end"]==abs(v["remove"]) and key not in closes and
              starts.setdefault(key,v["id"])==v["id"],"ticket")
        w=(t-1)//128
        for k in ("stale","present","sync"):totals[w][k]+=v[k]
        sums[t]["attempts"]+=v["attempts"]
        sums[t]["async"]+=v["async"]
        if v["end"]:
            closes[key]=v
            sums[t]["removed"]+=v["remove"]==1
            sums[t]["expired"]+=v["remove"]<0
            sums[t]["saved"]+=v["save"]==2
            sums[t]["unload"]+=v["unload"]
            if v["remove"]==1 and g<v["latest"]:
                totals[w]["oldwins"]+=1
                tables["oldwin"].append(dict(job=j,**v))
        if v["stale"]+v["present"]>0:
            groups[w].add(n)
            failures[n][t]+=v["stale"]+v["present"]
    check(len(closes)==len(set(starts.values()))==len(starts) and
          set(starts.values())==set(range(1,len(starts)+1)),"not terminal")
    for t,b in by.items():
        seq=sums[t]
        check(all(seq[k]==b[k] for k in ("removed","expired","saved","unload")) and
              seq["attempts"]==b["polls"] and seq["async"]==b["waiting"],"ticket effects")
    for w in range(13):
        holders=groups[w]
        tables["rolled"].append(dict(job=j,phase=w,**{k:totals[w][k] for k in ("stale","present","sync","oldwins")},
            holders=len(holders),persistent=sum(all(t in failures[h] for t in
            range(w*128+1,w*128+129)) for h in holders)))
    return closes,failures


def replay(tables,j,lines,closes,failures,by):
    pending={}
    admission={}
    retire={}
    seen=set()
    revive=Counter()
    closed=Counter()
    consumed=Counter()
    owned=defaultdict(dict)
    tasks={}
    releases=[]
    end=0
    effects=Counter()
    totals=defaultdict(Counter)
    winners={(v["node"],v["latest"]):v for v in closes.values() if v["remove"]==1}
    check(len(winners)==sum(v["remove"]==1 for v in closes.values()),"second commit")
    for line in lines:
        t,ns,e,i,g,x,z,a,b,c=line.strip().split(",")
        t,ns,i,g,x,z,a,b,c=map(int,(t,ns,i,g,x,z,a,b,c))
        if e in ("begin","end"):
            if e=="end":
                check(a==28,"probe count")
                end+=1
            continue
        if e=="task":
            tasks[i]=dict(cx=x,cz=z,radius=a,target=b,cancel=-1,done=-1)
            continue
        if e=="state":
            if b==2:tasks[a]["cancel"]=t
            if b==3 and c==-1:tasks[a]["done"]=t
            continue
        key=(i,g)
        if e=="issue":
            check(key not in seen and i not in pending and not owned[i] and
                  closes[key]["start"]==t and closes[key]["begin"]==a,"admission")
            pending[i]=g
            admission[key]=t,ns,x,z
            seen.add(key)
            totals[t]["issue"]+=1
        elif e=="revive":
            check(pending.pop(i)==g and key not in winners,"withdraw")
            retire[key]=(t,ns,"return")
            revive[t]+=1
        elif e in ("acq","rel"):
            check(c==int(i in pending),"activity")
            if e=="acq":
                check(a not in owned[i],"duplicate claim")
                owned[i][a]=t
            else:
                first=owned[i].pop(a)
                if i in failures and any(first<=k<=t for k in failures[i]):
                    releases.append((i,g,x,z,a,first,t))
        elif e=="ready":
            check(a==b==int(i in pending),"compare and remove")
            consumed[t]+=1
            if a:
                check(pending.pop(i)==g and winners[key]["step"]==t,"wrong winner")
                retire[key]=(t,ns,"remove")
                closed[t]+=1
        elif e in ("save","unload"):
            check((key,e) not in effects and key in winners and winners[key]["step"]==t,"effect")
            effects[key,e]=1
            check(winners[key][e]==(1+a if e=="save" else 1),"save")
        else:check(e=="swap","event "+e)
    check(end==1 and seen==set(closes) and not pending and not any(owned.values()),"terminal")
    check(sum(revive.values())+len(winners)==len(seen) and all(
          int(bool(v[k]))==effects[key,k] for key,v in winners.items() for k in ("save","unload")),"closure")
    check(set(retire)==seen,"withdrawal coverage")
    ages=defaultdict(list)
    for key,(lo,start,x,z) in admission.items():
        n,g=key
        hi,end,kind=retire[key]
        ticket=closes[key]
        actual=winners.get(key,{})
        check(start<=end and lo<=hi and lo<=ticket["step"],"time reversal")
        ages[(lo-1)//128].append((end-start,ticket["step"]-lo,kind,hi))
        if kind=="return" or ticket["latest"]!=g or actual.get("generation")!=g or hi-lo>=32:
            tables["lineage"].append(dict(job=j,node=n,x=x,z=z,generation=g,start=lo,end=hi,reason=kind,
                span_ns=end-start,issued=ticket["id"],terminal=ticket["step"],wins=ticket["remove"],
                consumed_generation=ticket["latest"],winner=actual.get("id",0),save=actual.get("save",0),
                level=actual.get("unload",0)))
    for w in range(13):
        age=ages[w]
        tables["age"].append(dict(job=j,phase=w,n=len(age),withdrawn=sum(kind=="return" for _,_,kind,_ in age),
           latest=max((end for _,_,_,end in age),default=-1),longest_ns=max((a for a,_,_,_ in age),default=0),
           longest_ticket=max((b for _,b,_,_ in age),default=0),
           pending_at_stop=sum(w<6 and end>768 for _,_,_,end in age),
           cross_stop=sum(1 for k,info in admission.items() if (info[0]-1)//128==w and w<6 and closes[k]["step"]>768)))
        ticks=range(w*128+1,min(1538,w*128+129))
        for t in ticks:
            check(totals[t]["issue"]==by[t]["issued"] and closed[t]==by[t]["removed"] and
                  consumed[t]==by[t]["removed"]+by[t]["expired"],"reconcile")
        tables["fate"].append(dict(job=j,phase=w,revived=sum(revive[t] for t in ticks),
                                  closed=sum(closed[t] for t in ticks),consumed=sum(consumed[t] for t in ticks)))
    deps=defaultdict(list)
    for r in tables["dependencies"]:
        if r["job"]==j:deps[r["task"]].append(r)
    for n,g,x,z,a,first,t in releases:
        overlaps=[r for r in deps[a] if first<=r["resumed"] and r["returned"]<=t]
        q=max(overlaps,key=lambda r:r["span_ns"],default={})
        tables["leases"].append(dict(job=j,node=n,gen=g,x=x,z=z,task=a,acquire=first,release=t,**tasks[a],
            failed_ticks=sum(first<=k<=t for k in failures[n]),
            **{k:q.get(k,"") for k in ("source","level","returned","resumed","span_ns")}))


def audit(tables,j,path,result):
    old.audit(tables,j,path,result,expected_inline=False)
    proofs(tables,j,path,enabled=False,monitor=False)
    by=laps(tables,j,path)
    closes,failures=tickets(tables,j,path,by)
    work=defaultdict(list)
    with gzip.open(path/f"{j}-life236.csv.gz","rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","life")
        lines=upstream.consume(tables,j,f,work,close=1537)
        replay(tables,j,upstream.observe(tables,j,lines),closes,failures,by)
    upstream.match(tables,j,work,close=1537)


def report(root,out):
    files=[*extras(d.JOBS),*(f"{j}-{key}.csv.gz" for j in d.JOBS for key in d.LOG)]
    old.prev.report(root,out,d,lambda _:[],files,audit)
    tables=defaultdict(list)
    old_tail(tables,root)
    prior.contrasts(tables,285,{j:root/"runs" for j in d.JOBS},[])
    account(tables,list(cases(out)),"probe",lambda r:0)
    work_windows(tables,root,d.JOBS)
    old.prev.write(tables,out)
    old.vertical(root,out,d.JOBS)


if __name__=="__main__":cli(report)
