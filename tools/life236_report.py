"""Replay holder and generation-task identities. Failures are compressed within a tick."""
from collections import Counter,defaultdict
import gzip
import life236_runs as d
from retry234_report import prev,r,check,read,write,cli,validate


def replay(tables,j,lines,stats,*,expected_sites=19,close=1153):
    by=defaultdict(Counter)
    active={}       # pending map by holder identity, not just coordinates
    calls=Counter()
    epochs=Counter()
    swaps=Counter()
    coords={}
    leases=defaultdict(dict)
    tasks={}
    last={}
    groups=defaultdict(set)
    blocking=defaultdict(set)
    first={}
    lastpoll={}
    attempts=Counter()
    joins=[]
    time=0
    event_counts=Counter()
    for line in lines:
        t,ns,e,i,g,x,z,a,b,c=line.strip().split(",")
        t,ns,i,g,x,z,a,b,c=map(int,(t,ns,i,g,x,z,a,b,c))
        check(ns>=time and -1<=t<=close,"time")
        time=ns
        row=by[t]
        row[e]+=1
        event_counts[e]+=1
        if e in ("end","begin"):
            check(a==expected_sites,"sites")
            continue
        if e=="task":
            check(i not in tasks and i>0 and a>=0,"task")
            tasks[i]=dict(job=j,task=i,x=x,z=z,radius=a,target=b,first=t,
                          runs=0,waits=0,cancel=-1,resume=-1,done=-1)
            continue
        if e=="state":
            q=tasks[a]
            if b==1:
                q["runs"]+=1
                if q["cancel"]>=0 and q["resume"]<0:q["resume"]=t
            elif b==2:
                if q["cancel"]<0:q["cancel"]=t
            else:
                check(b==3 and -1<=c<=3,"future")
                if c<0:q["done"]=t
                else:q["waits"]+=1
            continue
        check(i>0 and coords.setdefault(i,(x,z))==(x,z),"identity")
        if e=="issue":
            check(not active.get(i) and calls[i]+1==a and epochs[i]+1==g and not leases[i],"issue")
            active[i]=True
            calls[i]+=1
            epochs[i]=g
            first[i,g]=t
            if a>1: row["overlap"]+=1
        check(g==epochs[i],"epoch")
        if e=="attach":
            check(a==calls[i] and b==swaps[i] and c in range(4),"attach")
        elif e=="swap":
            swaps[i]+=1
            check(a==swaps[i],"save dependency")
        elif e=="revive":
            check(active[i] and a==calls[i],"reactivation")
            active[i]=False
        elif e in ("acq","rel"):
            q=tasks[a]
            check(max(abs(q["x"]-x),abs(q["z"]-z))<=q["radius"] and c==active[i],"claim area")
            if e=="acq":
                check(a not in leases[i],"duplicate lease")
                leases[i][a]=t
            else:
                start=leases[i].pop(a)
                joins.append((i,g,a,start,t))
            # The atomic operation precedes its probe. Record any races, never sort by count.
            if len(leases[i])!=b:row["race"]+=1
        elif e=="fail":
            check(b==active[i] and c==calls[i]>0 and (t,i) not in last,"first failure")
            last[t,i]=b
            row["pending"]+=b
            if len(leases[i])!=a:row["unresolved"]+=1
            for task in leases[i]:
                blocking[i,task].add(t)
        elif e=="polls":
            check(a>=1 and (t,i) in last,"no failure")
            stale=last.pop((t,i))==0
            row["failed"]+=a
            if stale:row["stale_group"]+=a
            groups[t].add(i)
            attempts[i]+=a
            lastpoll[i]=t
        elif e=="ready":
            check(a==b==active[i] and c==calls[i]>0,"pending remove")
            if c>1 and a:row["double"]+=1
            if a:active[i]=False
            row["removed"]+=a
            calls[i]-=1
        elif e=="save":
            row["accepted"]+=a
        else:
            check(e in ("issue","unload"),"event "+e)
    check(event_counts["end"]==1 and e=="end" and not last,"shutdown")
    check(not any(calls.values()) and not any(active.values()) and not any(leases.values()),"undrained")
    for t,s in enumerate(stats,1):
        v=by[t]
        check(v["issue"]==v["attach"]==s["initial"] and v["ready"]==s["eligible"]
              and v["removed"]==s["removed"] and v["failed"]==s["generation"]+s["sync"]
              and v["polls"]==s["distinct"],"retry "+str(t))
    for w in range((close-1)//128):
        ticks=range(128*w+1,128*w+129)
        total=sum((by[t] for t in ticks),Counter())
        seen=[groups[t] for t in ticks]
        tables["leases"].append(dict(job=j,stage=w,
            **{k:total[k] for k in ("issue","revive","overlap","fail","pending","failed","stale_group",
                "ready","removed","double","swap","save","accepted","unload","acq","rel","race","unresolved")},
            holders=len(set.union(*seen)),persistent=len(set.intersection(*seen)),
            end=sum(by[t]["issue"]-by[t]["ready"] for t in range(-1,ticks.stop)),
            peak=max(by[t]["failed"] for t in ticks),last=max((t for t in ticks if groups[t]),default=0)))
    for i,g,a,lo,hi in joins:
        if not blocking[i,a]:continue
        ticks=blocking[i,a]
        q=tasks[a]
        tables["claims"].append(dict(job=j,id=i,x=coords[i][0],z=coords[i][1],epoch=g,task=a,cx=q["x"],cz=q["z"],
            acquisition=lo,release=hi,ticks=len(ticks),first=min(ticks),last=max(ticks),age=hi-lo,
            **{k:q[k] for k in ("radius","target","runs","waits","cancel","resume","done")}))
    for i,n in attempts.most_common():
        tables["holders"].append(dict(job=j,id=i,x=coords[i][0],z=coords[i][1],epochs=epochs[i],
            start=first[i,1],last=lastpoll[i],failed=n,open=calls[i],leases=len(leases[i])))
    tables["drain"].append(dict(job=j,last=max(lastpoll.values(),default=0),
        tail=max(0,max(lastpoll.values(),default=0)-768),open=sum(calls.values()),
        leases=sum(map(len,leases.values())),pending=sum(active.values()),
        close_issue=by[close]["issue"],close_ready=by[close]["ready"],
        close_unload=by[close]["unload"],close_save=by[close]["accepted"],
        close_release=by[close]["rel"],tasks=len(tasks),cancelled=sum(q["cancel"]!=-1 for q in tasks.values()),
        max_age=max((hi-lo for _,_,_,lo,hi in joins),default=0)))


def one(tables,path,j):
    targets=prev.validate(read(path/(j+"-pace233.csv.gz")),d.prev.prev.ISLANDS[j[1]])
    result=r.one(path,j,second_positions=targets)
    stats=read(path/(j+"-retry234.csv.gz"))
    check(len(stats)==1152,"tail")
    validate(stats[:896],result[-1])
    check(all(v["step"]==t and min(v.values())>=0 and v["span"]>0 and
              v["generation"]+v["sync"]==v["normal"]+v["waiting"]+v["exceptional"]
              for t,v in enumerate(stats,1)),"extended tail")
    with gzip.open(path/(j+"-life236.csv.gz"),"rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","header")
        replay(tables,j,f,stats)
    r.summarize(tables,j,result,default_space=False)


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-"+s+".csv.gz" for j in d.JOBS for s in
               ("pace233","retry234","life236")],d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    write(tables,out)


if __name__=="__main__":
    cli(report)
