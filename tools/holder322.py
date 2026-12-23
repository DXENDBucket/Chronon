"""Join original unload and revival events to task references, selected dependencies and FULL producers."""
from collections import Counter,defaultdict
import gzip
import full243_report as full
from admission318_report import r,check

def ledger(t,j,path):
    producers=defaultdict(list)
    owner={}
    active={}
    live=Counter()
    latest={}
    pending=set()
    counters=defaultdict(Counter)
    generations={}
    origins={}
    tasks={}
    released={}
    cancelled={}
    seen=set()
    with gzip.open(path/f"{j}-life236.csv.gz","rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","columns")
        lines=full.consume(t,j,f,producers,close=1537)
        for line in full.observe(t,j,lines):
            step,at,k,n,g,x,z,a,b,c=line.strip().split(",")
            step,at,n,g,x,z,a,b,c=map(int,(step,at,n,g,x,z,a,b,c))
            if k in ("begin","end"):
                check(a==28 and k not in seen,"hook count")
                seen.add(k)
                continue
            if k=="task":
                check(n not in tasks,"duplicate task")
                tasks[n]=(x,z,a,b)
                continue
            if k=="state":
                check(a in tasks,"unknown task")
                if b==2:cancelled[a]=(step,at)
                if b==3 and c<0:
                    check(a not in released,"double termination")
                    released[a]=(step,at)
                continue
            check(owner.setdefault(n,(x,z))==(x,z),"holder changed position")
            counts=counters[step]
            if k=="issue":
                check(n not in pending and latest.get(n,0)+1==g,"generation")
                latest[n]=g
                origins[n]=(step,at)
                live[n]+=1
                check(a==live[n],"initial count")
                pending.add(n)
                counts["issued"]+=1
                continue
            check(latest[n]==g,"event for wrong generation")
            if k=="ready":
                check(a==b==int(n in pending) and c==live[n]>0,"pending table conditional removal")
                pending.discard(n)
                live[n]-=1
                counts["removed" if a else "expired"]+=1
                continue
            if k=="unload":
                counts["unload"]+=1
                continue
            if k=="swap":continue
            if k=="revive":
                check(n in pending and live[n]==a and (n,g) not in generations,"not a new revival")
                pending.remove(n)
                generations[n,g]=dict(job=j,node=n,generation=g,x=x,z=z,issued=origins[n][0],
                    reactivated=step,wait_ns=at-origins[n][1],open=a,acquired=0,released=0,
                    first=-1,last=-1,failures=0,tail=0)
                continue
            rec=generations[n,g]
            check(n not in pending and live[n]>0 and c==0,"expected a withdrawn holder")
            if k=="acq":
                check((n,a) not in active and a in tasks and b>=1,"unbound acquisition")
                rec["acquired"]+=1
                active[n,a]=g,step,at
            elif k=="rel":
                gen,start,stamp=active.pop((n,a))
                check(gen==g and at>=stamp and b>=0,"bad release")
                rec["released"]+=1
                tx,tz,radius,goal=tasks[a]
                t["references"].append(dict(job=j,node=n,generation=g,x=x,z=z,task=a,tx=tx,tz=tz,
                    radius=radius,goal=goal,start=start,end=step,acq_ns=stamp,rel_ns=at,span_ns=at-stamp,remaining=b))
            elif k=="failed":
                check(a>0 and b>0,"missing original nonzero reference")
                if rec["first"]<0:rec["first"]=step
                rec["last"]=step
                rec["failures"]+=a
                if 641<=step<=768:rec["tail"]+=a
                counts["refused"]+=a
                t["failures"].append(dict(job=j,tick=step,node=n,generation=g,failures=a,first_refs=b))
            else:raise ValueError(k)
    check(seen=={"begin","end"} and not active and not pending and not any(live.values())
          and set(released)==set(tasks),"unfinished work")
    for rec in generations.values():
        n=rec["node"]
        rec.update(latest=latest[n],reregistered=int(latest[n]>rec["generation"]))
        check(rec["acquired"]==rec["released"],"reference balance")
        t["generations"].append(rec)
    expected=defaultdict(Counter)
    for v in r.core.read(path/f"{j}-lap.csv.gz"):
        for k in ("issued","expired","removed","refused","unload"):expected[v["step"]][k]+=v[k]
    check(all(expected[k]==counters[k] for k in set(expected)|set(counters)),"incomplete ledger")
    refs=[v for v in t["references"] if v["job"]==j]
    for v in refs:
        key=v["task"]
        v["cancel"]=cancelled.get(key,(-1,-1))[0]
        v["after_cancel_ns"]=v["rel_ns"]-cancelled[key][1] if key in cancelled else -1
        check(v["rel_ns"]<=released[key][1],"reference after completion")
    waits=[v for v in t["dependencies"] if v["job"]==j]
    actual=[v for group in producers.values() for v in group]
    match(t,j,refs,waits,producers,cancelled,actual)


def link(t,j,w,producers):
    start=w["start_ns"]
    callback=start+w["until_continuation_ns"]
    finish=start+w["span_ns"]
    p,=producers[w["source"]]
    check((p["x"],p["z"])==(w["x"],w["z"]),"wrong producer location")
    post=p["start_ns"]
    wrap=post+p["sort_ns"]
    run=wrap+p["executor_ns"]
    done=run+p["bridge_ns"]+p["conversion_ns"]
    def overlap(lo,hi):return max(0,min(hi,callback)-max(lo,start))
    # A holder can also return a different result before its one observed FULL producer runs.
    # Call the producer compatible only inside its completion window. Store the rejected joins too.
    compatible=int(start<=done<=callback<=post+p["span_ns"])
    sort=overlap(post,wrap)*compatible
    execute=overlap(wrap,run)*compatible
    body=overlap(run,done)*compatible
    other=callback-start-sort-execute-body
    check(other>=0 and callback<=finish,"bad wait")
    t["fullwait"].append(dict(job=j,task=w["task"],seq=w["seq"],node=w["source"],producer=p["work"],
        start=w["returned"],wrapped=p["wrapped"],called=p["called"],resumed=w["resumed"],
        compatible=compatible,callback_minus_return=callback-done,span=finish-start,queue=sort,executor=execute,body=body,other=other,resume=finish-callback))

def match(t,j,refs,waits,producers,cancelled,actual):
    service=defaultdict(list)
    full.service(service,j,actual,close=1537)
    t["production"].extend(service["service"])
    bytask=defaultdict(list)
    for h in refs:bytask[h["task"]].append(h)
    long={}
    for w in waits:
        if w["level"]==11:
            link(t,j,w,producers)
        if w["span_ns"]<1_000_000_000:continue
        start=w["start_ns"]
        end=start+w["until_continuation_ns"]
        task=w["task"]
        holders=[h for h in bytask[task] if h["acq_ns"]<=start<=end<=h["rel_ns"]]
        check(holders and w["level"]==11 and task not in long,"long wait class")
        # Match the waiting task to the real producer by the source object, not coordinates.
        p,=producers[w["source"]]
        posted=p["start_ns"]
        wrapped=posted+p["sort_ns"]
        called=wrapped+p["executor_ns"]
        returned=called+p["bridge_ns"]+p["conversion_ns"]
        check(p["main"]==1 and posted<=end and start<=returned<=end<=posted+p["span_ns"]
              and t["fullwait"][-1]["compatible"]==1,"producer time")
        stop,at=cancelled.get(task,(-1,-1))
        line=dict(job=j,task=task,count=len(holders),wait=w["returned"],cancel=stop,
            source=p["source"],x=p["x"],z=p["z"],producer=p["work"],posted=p["posted"],wrapped=p["wrapped"],
            called=p["called"],resumed=w["resumed"],released=max(h["end"] for h in holders),
            wait_ns=w["span_ns"],sort_ns=p["sort_ns"],until_wrap_ns=wrapped-start,executor_ns=p["executor_ns"],
            conversion_ns=p["conversion_ns"],submit_to_run_ns=w["submit_to_run_ns"],
            release_after_cancel_ns=max(h["rel_ns"] for h in holders)-at if at>=0 else -1)
        long[task]=line
        t["long"].append(line)
    # Strict inner ticks avoid ambiguous acquire/release boundary order.
    spans=defaultdict(list)
    for v in refs:
        if v["task"] in long:spans[v["node"],v["generation"]].append(v)
    tail=[]
    for e in t["failures"]:
        if e["job"]!=j:continue
        ix=e["tick"]
        links=[v for v in spans[e["node"],e["generation"]] if v["start"]<ix<v["end"]
             and long[v["task"]]["wait"]<ix<long[v["task"]]["resumed"]]
        e["waiting"]=len(links)
        e["before_wrap"]=sum(ix<long[v["task"]]["wrapped"] for v in links)
        e["cancelled"]=sum(0<=v["cancel"]<ix for v in links)
        e["sole"]=links[0]["task"] if len(links)==e["first_refs"]==1 else -1
        if 641<=ix<=768:tail.append(e)
    t["exposure"].append(dict(job=j,dependencies=len(waits),tasks=len(bytask),references=len(refs),
        long_waits=len(long),crossing=sum(v["start"]<=768<v["end"] for v in refs),
        full=len(actual),pending=sum(v["posted"]<=768<v["wrapped"] for v in actual),
        converted=sum(v["called"]<=768 for v in actual),holders=len({e["node"] for e in tail}),
        attempts=sum(e["failures"] for e in tail),
        **{k:sum(e["failures"] for e in tail if e[k]>0) for k in ("waiting","before_wrap","cancelled","sole")}))


def cohorts(t,j,records):
    rows=[e for e in t["generations"] if e["job"]==j]
    by=defaultdict(list)
    for r in rows:by[r["reactivated"]].append(r)
    refs=[r for r in t["references"] if r["job"]==j]
    waiting={w["task"]:w for w in t["long"] if w["job"]==j}
    observations=[r for r in t["dependencies"] if r["job"]==j]
    check(sum(r["revived"] for r in records)==len(rows),"reactivation total")
    for stamp,part in by.items():
        node={(r["node"],r["generation"]) for r in part}
        before,=[r for r in records if r["tick"]==stamp]
        after=records[before["frame"]-1]
        check(after["revived"]==len(part) and all(r["issued"]<=stamp for r in part),"map difference")
        held=[r for r in refs if (r["node"],r["generation"]) in node]
        ids={r["task"] for r in held}
        waits=[r for r in observations if r["task"] in ids]
        long=[r for r in held if r["task"] in waiting]
        fw=[r for r in t["fullwait"] if r["job"]==j and r["task"] in ids]
        t["cohorts"].append(dict(job=j,step=stamp,station=before["station"],next=before["next"],
            scan=before["scan"],gate=before["gate"],queued=before["queued"],polls=before["polls"],
            restored=len(part),acquired=sum(v["acquired"]>0 for v in part),refs=len(held),tasks=len(ids),
            longest_ns=max((r["span_ns"] for r in held),default=0),
            full_waits=len(fw),different=sum(1-v["compatible"] for v in fw),max_full_ns=max((v["span"] for v in fw),default=0),
            max_sort_ns=max((v["queue"] for v in fw),default=0),
            waiting=len(waits),longest_wait_ns=max((r["span_ns"] for r in waits),default=0),
            long_holders=len({r["node"] for r in long}),long_tasks=len({r["task"] for r in long}),
            last_release=max((v["end"] for v in held),default=-1),expired_next=after["expired"],
            failed_holders=sum(r["failures"]>0 for r in part),failed=sum(r["failures"] for r in part),
            tail=sum(r["tail"] for r in part),last=max(r["last"] for r in part),
            later_generation=sum(r["reregistered"] for r in part)))
