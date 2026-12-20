"""Compare full intervals with fixed inputs, actual actions, queue states and recovery."""
from collections import defaultdict
import gzip
import math
import empty287_runs as d
import lap285_report as survey
import visit255_report as visit
from ground277_report import old,proofs,extras,check,cli,prior
from contact280_report import account,cases,rows,LIMITS
from flight283_report import work_windows

PAIRS=[(f"{i}BM",f"{i+1}BM") for i in range(0,10,2)]
FAMILIES={"ordinary":PAIRS[:3],"fixed":PAIRS[3:4],"survey":PAIRS[4:]}


def travels(tables,j,path):
    # Link by actual visit and command interval, never infer what the client saw at a repeated X.
    obs=visit.parse(path/(j+"-visit.csv.gz"))
    cmd=[v for v in obs if v["event"]=="order"]
    arrived={v["step"]:v for v in obs if v["event"]=="player"}
    frames=visit.read(path/(j+"-receive.csv.gz"))
    history=defaultdict(lambda:defaultdict(list))
    for v in obs:history[v["x"]][v["event"]].append(v)
    last={}
    links={}
    for x in range(32,225,32):
        links.update(visit.link(history[x]["send"],[v for v in frames if v["x"]==x]))
    check(len(cmd)==248 and cmd[-1]["x"]==0,"route")
    for i,(a,b) in enumerate(zip(cmd,cmd[1:])):
        t,x=a["step"],a["x"]
        if not x:continue  # Factory stays occupied. Only seven remote centres rotate.
        got=arrived[t+1]
        check(got["x"]==x and got["a"]==x*32+21 and a["ns"]<=got["ns"]<b["ns"],"actual position")
        events=history[x]
        def pick(k):return visit.first(events,k,a["ns"],b["ns"])
        send,sim=map(pick,("send","simulate"))
        client=links.get(send["ns"]) if send else None
        prior_order=last.get(x)
        gap=t-prior_order["step"] if prior_order else -1
        unloaded=visit.first(events,"unload",prior_order["ns"],a["ns"]) if prior_order else None
        state,=[v for v in events["state"] if v["step"]==t]
        last[x]=a
        # Keep a client-side handling timestamp distinct from the send and the next command.
        sends=[v for v in events["send"] if a["ns"]<=v["ns"]<b["ns"]]
        mapped=[links[v["ns"]] for v in sends if v["ns"] in links]
        accepted=[v for v in mapped if v["accepted"]]
        margin=max((b["epoch"]-v["epoch"] for v in accepted),default=None)
        check((margin is not None and margin>0)==bool(client and client["accepted"]
              and client["epoch"]<b["epoch"]),"later replacement also counts")
        tables["timeliness"].append(dict(job=j,step=t,x=x,phase=(t-1)//128,
            sends=len(sends),mapped=len(mapped),accepted=len(accepted),margin_ns=margin if margin is not None else "",
            frame=int(margin is not None and margin>0),safe5=int(margin is not None and margin>5_000_000),
            joint=int(bool(sim) and margin is not None and margin>0),
            joint5=int(bool(sim) and margin is not None and margin>5_000_000)))
        tables["stay"].append(dict(job=j,step=t,x=x,phase=(t-1)//128,cycle=i//8+1,dwell=b["step"]-t,
            revisit=gap,prior_unload=int(bool(unloaded)) if prior_order else -1,level=state["b"],
            available=int(bool(state["a"]&4)),actual=got["a"]/2,player_ns=got["ns"]-a["ns"],
            dwell_ns=b["ns"]-a["ns"],send=int(bool(send)),linked=int(bool(client)),
            before=int(bool(client and client["accepted"] and client["epoch"]<b["epoch"])),
            sim=int(bool(sim))))
    data=[v for v in tables["stay"] if v["job"]==j]
    check(len(data)==217,"remote visits")
    for w in range(1,6):
        selected=[v for v in data if v["phase"]==w]
        gaps=[v["revisit"] for v in selected if v["revisit"]>0]
        tables["tour"].append(dict(job=j,phase=w,visits=len(selected),returns=len(gaps),
            low=min(gaps,default=-1),high=max(gaps,default=-1),unloaded=sum(v["prior_unload"]==1 for v in selected),
            **{k:sum(v[k] for v in selected) for k in ("available","send","linked","before","sim")}))


def audit(tables,j,path,result):
    old.audit(tables,j,path,result,expected_inline=False)
    proofs(tables,j,path,enabled=d.layer(j),monitor=False)
    travels(tables,j,path)
    by=survey.laps(tables,j,path,detail=d.detail(j),active=d.active(j))
    for w in range(12):
        batch=[by[t] for t in range(128*w+1,128*w+129)]
        tables["stocktake"].append(dict(job=j,phase=w,
            nonempty=sum(v["open"]>0 for v in batch),zero=sum(v["staged"]==0 for v in batch),
            unmatched_peak=max((v["open"]-v["staged"] for v in batch),default=0),
            pending_peak=max(v["staged"] for v in batch),
            forced=sum(v["forced"]>0 for v in batch),terminal=sum(v["staged"]==0 and v["open"]>0 for v in batch)))
    if not d.detail(j):return
    closes,failures=survey.tickets(tables,j,path,by)
    work=defaultdict(list)
    with gzip.open(path/f"{j}-life236.csv.gz","rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","life")
        lines=survey.upstream.consume(tables,j,f,work,close=1537)
        survey.replay(tables,j,survey.upstream.observe(tables,j,lines),closes,failures,by)
    survey.upstream.match(tables,j,work,close=1537)


def metrics(data):
    n=len(data)
    elapsed=sorted(r["work"] for r in data)
    def q(p):return elapsed[math.ceil(p*n)-1]/1e6
    return dict(n=n,mean_ms=sum(elapsed)/n/1e6,p50_ms=q(.5),p95_ms=q(.95),p99_ms=q(.99),
        max_ms=q(1),over50=sum(x>50_000_000 for x in elapsed),
        **{k:sum(r[k] for r in data) for k in prior.FIELDS+prior.COUNTS})


def boundaries(tables,root,active):
    # Keep the end-of-drain queue and each use of spare budget on the same step axis.
    for j in d.JOBS:
        source=root/"runs"
        laps=old.prev.read(source/f"{j}-lap.csv.gz")
        tail=old.prev.read(source/f"{j}-tail247.csv.gz")
        groups=defaultdict(list)
        for v in laps:
            if 1<=v["step"]<=1536:groups[v["step"]].append(v)
        timeline=[]
        for t in range(1,1537):
            q=groups[t]
            def total(k):return sum(r[k] for r in q)
            def last(k):return sum({r["world"]:r[k] for r in q}.values())
            w=active[j][t-1] if t<=768 else tail[t-769]
            item=dict(job=j,step=t,phase=(t-1)//128,
                **{k:total(k) for k in ("checked","held","issued","refused","expired","removed","saved","unload","cut")},
                offered=sum(v["marked"]>0 for v in q),open=last("open"),pending=last("staged"),
                alloc=w["alloc"],work=w.get("work",""),raw=w["span"] if t>768 else "",
                unload_ns=w.get("unload",""),sim=w.get("simulated",""),sent=w.get("sent",""),
                checks=w.get("saveChecks",""))
            check(item["open"]>=item["pending"] and item["refused"]+item["issued"]==w.get("submitted",
                   item["refused"]+item["issued"]),"interval")
            timeline.append(item)
        tables["interval"].extend(timeline)
        for field in ("offered","cut","issued","refused","removed","saved","expired","unload","open","pending","held"):
            times=[v["step"] for v in timeline if v[field]]
            tables["clear"].append(dict(job=j,metric=field,first=min(times,default=-1),
                last=max(times,default=-1),at_stop=timeline[767][field],late=sum(t>768 for t in times),
                maximum=max(v[field] for v in timeline)))
        for phase in range(12):
            region=timeline[128*phase:128*(phase+1)]
            tables["flow"].append(dict(job=j,phase=phase,offered=sum(r["offered"] for r in region),
                full=sum(v["open"]>0 and v["pending"]==0 for v in region),
                no_effect=sum(v["refused"]>0 and not v["removed"] for v in region),
                excess=sum(v["open"]-v["pending"] for v in region),peak=max(v["held"] for v in region),
                last=region[-1]["open"],pending=region[-1]["pending"]))


def summarize(tables,root,out):
    data=list(cases(out))
    active=work_windows(tables,root,d.JOBS)
    after=rows(out,"after")
    ops=rows(out,"rotation")
    check(len(data)==70 and len(ops)==130,"worlds")
    boundaries(tables,root,active)
    for study,pairs in FAMILIES.items():
        subset=[r for r in data if any(r["job"] in pair for pair in pairs)]
        parts=defaultdict(list)
        account(parts,subset,"arm",lambda r:int(d.active(r["job"])))
        for name,output in parts.items():tables[name].extend(dict(study=study,**v) for v in output)
        for arm in (0,1):
            jobs=[pair[arm] for pair in pairs]
            trials=[v for v in subset if v["job"] in jobs]
            check(len(trials)==len(jobs)*7,"missing attempts")
            def total(k):return sum(v[k] for v in trials)
            def queue(k,start,end):return sum(int(v[k]) for v in ops if v["job"] in jobs and start<=int(v["phase"])<end)
            tag=dict(study=study,arm=arm)
            for phase in [-1,*range(6)]:
                loops=[r for j in jobs for i,r in enumerate(active[j]) if phase==-1 or i//128==phase]
                cost=metrics(loops)
                if phase!=-1:
                    tables["pressure"].append(dict(**tag,phase=phase,**cost))
                    continue
                tables["groups"].append(dict(**tag,**cost,attempts=len(trials),saved=total("saved"),
                    **{f"by{ms}":sum(0<=v["effect"]<=ms*1_000_000 for v in trials) for ms in LIMITS},
                    awaiting=sum(v["status"]=="awaiting" for v in trials),departed=sum(v["status"]=="reach" for v in trials),
                    get_ns=total("get_ns"),to_publish=total("to_publish"),to_send=total("to_send"),
                    tail_B=sum(int(v["alloc"]) for v in after if v["job"] in jobs),
                    **{prefix+k:queue(k,lo,hi) for prefix,lo,hi in [("main_",0,6),("tail_",6,12),("close_",12,13)]
                    for k in ("marks","cut","issued","held","removed","expired","refused","saved","unload")}))
        for a,b in pairs:
            check(not d.active(a) and d.active(b) and d.layer(a)==d.layer(b) and d.detail(a)==d.detail(b),"pair")
            for x in range(32,225,32):
                p,q=([r for r in subset if r["job"]==j and r["x"]==x][0] for j in (a,b))
                tables["paired"].append(dict(study=study,control=a,test=b,x=x,a=p["status"],b=q["status"],
                    control_ns=p["effect"],test_ns=q["effect"],delta_get=q["get_ns"]-p["get_ns"],
                    delta_publish=q["publish"]-p["publish"],delta_send=q["send"]-p["send"],
                    delta_packet=q["packet"]-p["packet"]))


def report(root,out):
    files=[*extras(d.JOBS),*(f"{j}-{k}.csv.gz" for j in d.JOBS for k in
                            (d.survey.LOG if d.detail(j) else ("lap",)))]
    old.prev.report(root,out,d,lambda _:[],files,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,287,{j:root/"runs" for j in d.JOBS},PAIRS)
    old.vertical(root,out,d.JOBS)
    summarize(tables,root,out)
    old.prev.write(tables,out)


if __name__=="__main__":cli(report)
