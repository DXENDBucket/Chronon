"""Archived, wall-clock bounds for server task ages. No game or driver launch."""
from collections import Counter,defaultdict
from statistics import mean
import csv
import gzip
import json

import life236_report as life
import retry234_report as retry
import pace233_report as pace
from pace233_report import r,read,check,write,cli


LIMIT=50_000_000
LIFE=("issue","revive","acq","rel","ready","removed","save","accepted","unload",
      "task","run","cancel","wait","exit")
COVER=("promoted","ready","sent","dropped","submitted","unloading","saveChecks","simulated",
       "inhabited","draws","block","fluid","shifts")
PHASE=("work","unload_ns","rest","cpu","alloc","simulated","ready","chunk_hits","sent","saveChecks",
       "removed","task_matched","task_wait_max","task_delay","overlap_age_ns","player_park_lb")


def total(group,key):
    return sum(t[key] for t in group)


def overlap(loop,i):
    """Conservative lower bounds in integer ns and tasks. Never treat idle as missing time."""
    t=loop[i]
    peak,count,ages=t["task_wait_max"],t["task_matched"],t["task_delay"]
    check(0<=peak<=ages<=peak*count and 0<=t["unload_ns"]<=t["span"],"age or duration")
    gap=peak
    outside=t["span"]-t["unload_ns"]
    k=i-1
    while gap and k>=0:
        prior=loop[k]
        outside+=min(gap,prior["span"]-prior["unload_ns"])
        gap=max(0,gap-prior["span"])
        k-=1
    outside+=gap  # No information about the time before the first interval.
    unit=max(0,peak-outside)
    ns=max(unit,ages-count*outside)
    number=(ns+unit-1)//unit if unit else 0
    check(0<=number<=count and 0<=ns<=ages,"bounds")
    return dict(non_unload_cap_ns=outside,overlap_age_ns=ns,overlap_count=number,
                peak_overlap_ns=unit)


def activity(tables,path,j,stats):
    filename=path/(j+"-life236.csv.gz")
    with gzip.open(filename,"rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","header")
        life.replay(defaultdict(list),j,f,stats)
    by=defaultdict(Counter)
    tasks={}
    with gzip.open(filename,"rt",encoding="ascii") as f:
        for row in csv.DictReader(f):
            t,ns,i,a,b,c=(int(row[k]) for k in ("step","ns","id","a","b","c"))
            op=row["event"]
            events=by[t]
            events[op]+=1
            if op=="ready": events["removed"]+=a
            if op=="save": events["accepted"]+=a
            if op=="task":
                tasks[i]=dict(job=j,id=i,cx=int(row["x"]),cz=int(row["z"]),radius=a,target=b,
                    start=t,acquired=0,released=0,cancel=None,resume=None,exit=None)
            if op in ("acq","rel"):
                tasks[a]["acquired" if op=="acq" else "released"]+=1
            if op!="state": continue
            task=tasks[a]
            if b==1:
                events["run"]+=1
                if task["cancel"] and not task["resume"]: task["resume"]=(t,ns)
            elif b==2:
                events["cancel"]+=1
                if not task["cancel"]: task["cancel"]=(t,ns)
            elif c<0:
                events["exit"]+=1
                task["exit"]=(t,ns)
            else:
                events["wait"]+=1
                task["last_wait"]=(t,ns,c)
    for q in tasks.values():
        if q["start"]>768 or not q["exit"] or q["exit"][0]<=768: continue
        w,c,r,e=(q.pop(k) for k in ("last_wait","cancel","resume","exit"))
        check(w[1]<=c[1]<=r[1]<=e[1] and q["acquired"]==q["released"],"tail state")
        tables["crossing"].append(dict(**q,returned=w[0],observed_status=w[2],
            cancelled=c[0],resumed=r[0],returned_null=e[0],
            wait_to_run_ns=r[1]-w[1],cancel_to_run_ns=r[1]-c[1],run_to_exit_ns=e[1]-r[1]))
    return by


def life_fields(by,lo,hi):
    return {"observed_"+("pending_check" if k=="ready" else k):
            sum(by[i][k] for i in range(lo,hi)) if by is not None else "" for k in LIFE}


def player_park(t):
    # Inclusion-exclusion. Both timers measure outermost calls on the main thread.
    return max(0,t["player_ns"]+t["park_ns"]-t["idle"]-t["span"])


def refused(t,c):
    # Conditional on 1.21.1, three unmodified ticking dimensions, saves enabled.
    # A visible map used for tickChunks cannot become empty without a publication.
    # Zero qualification calls then requires at least one false budget test.
    return int(t["chunks_n"]==t["unload_n"]==3 and t["save_n"]==0 and
               c["holders"]>0 and not c["promoted"] and not c["saveChecks"])


def aggregate(tables,n,j,ts,by):
    debt=0
    for w in range(6):
        a=ts[128*w:128*(w+1)]
        work=sorted(t["work"] for t in a)
        fixed=dict(source=n,job=j,stage=w,period=32>>w if w else 0)
        clock=dict(n=len(a),mean_ns=mean(work),p50_ns=work[63],p95_ns=work[121],
                   p99_ns=work[126],max_ns=work[-1],over50=sum(v>LIMIT for v in work))
        blocks=[total(a[k:k+32],"work") for k in range(0,128,32)]
        start=peak=debt
        for t in a:
            debt=max(0,debt+t["work"]-LIMIT)
            peak=max(peak,debt)
        tables["budget"].append(dict(**fixed,**{"block"+str(k)+"_ns":v for k,v in enumerate(blocks)},
            exceeded=sum(b>32*LIMIT for b in blocks),sustained=int(min(blocks)>32*LIMIT),
            start_debt_ns=start,peak_debt_ns=peak,end_debt_ns=debt))
        tables["clock"].append(dict(**fixed,**clock,
            **{k:total(a,k) for k in ("span","idle","yield_ns","work","cpu","cycles","alloc","body",
                "engine","outside","unload_ns","rest","chunks_ns","simulation_ns","command_ns",
                "task_ns","chunk_ns","park_ns","player_ns","player_park_lb","connection_ns","send_ns","save_ns")}))
        tables["dispatch"].append(dict(**fixed,
            **{k:total(a,k) for k in ("queued","task_n","task_matched","task_delay","overlap_age_ns",
                       "overlap_count","chunk_n","chunk_hits","idle_n","pkt_in","pkt_out","byte_in","byte_out")},
            age_mean_ns=total(a,"task_delay")/total(a,"task_matched") if total(a,"task_matched") else "",
            age_max_ns=max(t["task_wait_max"] for t in a),
            queue_mean=total(a,"queue")/len(a),queue_peak=max(t["queue"] for t in a),queue_end=a[-1]["queue"],
            peak_overlap_ns=max(t["peak_overlap_ns"] for t in a),
            ticks_overlap=sum(t["overlap_age_ns"]>0 for t in a),
            ticks_balanced=sum(t["queued"]==t["task_matched"] for t in a),
            ticks_three_misses=sum(t["chunk_n"]-t["chunk_hits"]==3 for t in a)))
        tables["service"].append(dict(**fixed,commands=sum(bool(t["command_ns"]) for t in a),
            refused_ticks_lb=total(a,"refused"),unvisited_visible=sum(t["refused"]*t["holders"] for t in a),
            **{k:total(a,k) for k in COVER},
            **{k:total(a,k) if n!=233 else "" for k in ("failed","initial","eligible","removed")},
            holder_end=a[-1]["holders"],ticking_end=a[-1]["ticking"],
            simulated_min=min(t["simulated"] for t in a),simulated_max=max(t["simulated"] for t in a),
            zero_save=sum(t["saveChecks"]==0 for t in a),no_idle=sum(t["idle_n"]==0 for t in a),
            **life_fields(by,128*w+1,128*w+129)))


def witnesses(tables,n,j,ts):
    def append(label,t):
        prev=ts[t["step"]-2] if t["step"]>1 else None
        tables["witnesses"].append(dict(source=n,job=j,reason=label,
            previous_target=prev["x"] if prev and prev["command_ns"] else "",
            **{k:t.get(k,"") for k in ("step","work","cpu","alloc","body","engine","outside","unload_ns",
                "park_ns","idle","player_ns","player_park_lb","task_wait_max","queue","failed","ready",
                "removed","saveChecks","sent","simulated","unloading")}))
    for t in ts:
        if t["player_park_lb"]>LIMIT: append("player_park",t)
    if n==233 or j[1]!="R": return
    yes=[t for t in ts[128:] if t["failed"]]
    for k in ("ready","removed","sent"):
        append("retry_peak_"+k,max(yes,key=lambda t:t[k]))
    no=[t for t in ts[128:] if not t["failed"] and not t["saveChecks"]]
    append("no_retry_no_checks",max(no,key=lambda t:t["work"]))


def limits(tables,n,j,ts):
    blocks=[ts[i:i+32] for i in range(128,len(ts),32)]
    def first(predicate):
        return next((a[0]["step"] for a in blocks if predicate(a)),"")
    tables["limits"].append(dict(source=n,job=j,
        over_start=first(lambda a:total(a,"work")>LIMIT*32),
        no_checks_start=first(lambda a:not total(a,"saveChecks")),
        no_idle_start=first(lambda a:not total(a,"idle_n")),
        retry_start=first(lambda a:all(t["failed"] for t in a)) if n!=233 else "",
        over100=sum(t["work"]>LIMIT*2 for t in ts[128:]),
        park_over50=sum(t["player_park_lb"]>LIMIT for t in ts[128:]),
        max_age_step=max(ts[128:],key=lambda t:t["task_wait_max"])["step"]))


def contrast(tables,n,j,ts):
    # Identical moment within the 8-location input cycle and the eight-tick factory wave.
    cells=defaultdict(list)
    for t in ts:
        if t["step"]<=128: continue
        step=t["step"]-1
        w=step//128
        period=32>>w
        cells[w,step%max(8,8*period)].append(t)
    for (w,phase),items in sorted(cells.items()):
        check(len({(t["x"],t["step"]%8) for t in items})==1,"alignment")
        yes=[t for t in items if t["failed"]]
        no=[t for t in items if not t["failed"]]
        if not yes or not no: continue
        for retrying,g in enumerate((no,yes)):
            tables["phase"].append(dict(source=n,job=j,stage=w,phase=phase,retrying=retrying,
                n=len(g),x=g[0]["x"],due=int(g[0]["step"]%8==1),
                steps=" ".join(str(t["step"]) for t in g),
                **{k:total(g,k) for k in PHASE}))
    for w in range(1,6):
        a=ts[w*128:(w+1)*128]
        for label in (False,True):
            g=[t for t in a if bool(t["failed"])==label]
            if not g: continue
            tables["exposure"].append(dict(source=n,job=j,stage=w,retrying=int(label),n=len(g),
                refused_ticks_lb=total(g,"refused"),
                no_save=sum(not t["saveChecks"] for t in g),no_idle=sum(not t["idle_n"] for t in g),
                over=sum(t["work"]>LIMIT for t in g),positive_ready=sum(t["ready"]>0 for t in g),
                positive_removal=sum(t["removed"]>0 for t in g),
                **{k:total(g,k) for k in ("failed",*PHASE)}))


def comparisons(tables):
    for n in (234,236):
        for j in ("0RM","1RM","all"):
            sub=[v for v in tables["phase"] if v["source"]==n and (v["job"]==j or j=="all")]
            for label in (0,1):
                rows=[v for v in sub if v["retrying"]==label]
                check(2*len(rows)==len(sub) and rows,"pairing")
                tables["comparison"].append(dict(source=n,job=j,retrying=label,groups=len(rows),
                    ticks=total(rows,"n"),**{k:mean(v[k]/v["n"] for v in rows) for k in PHASE}))


def tail(tables,n,j,stats,by):
    end=len(stats)
    after=stats[768:]
    def last(k):
        return max((t["step"] for t in stats if t[k]),default=0)
    for start in range(768,end,128):
        a=stats[start:start+128]
        tables["tail"].append(dict(source=n,job=j,stage=start//128,n=len(a),
            **{k:total(a,k) for k in ("span","initial","generation","sync","eligible","removed")},
            active=sum(bool(t["generation"]+t["sync"]) for t in a),
            **life_fields(by,start+1,start+129)))
    removed=last("removed")
    failure=max(last("generation"),last("sync"))
    stop=max(removed,last("initial"),last("eligible"),failure,768)
    tables["recovery"].append(dict(source=n,job=j,end=end,
        last_failure=failure,last_initial=last("initial"),last_eligible=last("eligible"),
        last_removed=removed,first_zero=next((t["step"] for t in after if not t["generation"] and not t["sync"]),""),
        elapsed_to_last_failure_ns=total(stats[768:failure],"span") if failure>768 else "",
        elapsed_to_last_activity_ns=total(stats[768:stop],"span"),quiet_suffix=end-stop,
        **life_fields(by,1153,1154)))


def report(root,out):
    tables=defaultdict(list)
    ref=json.loads((root.parent/"214/runs/manifest.json").read_text(encoding="utf8"))
    for n,mod,extra in ((233,pace,()),(234,retry,("retry234",)),(236,life,("retry234","life236"))):
        path=root.parent/str(n)/"runs"
        jobs=mod.d.JOBS
        names=r.names(jobs)+[j+"-"+suffix+".csv.gz" for j in jobs for suffix in ("pace233",*extra)]
        meta=r.prev.f.old.manifest(path,names)
        check(meta["snapshot"]==ref["snapshot"] and meta["jobs"]==jobs and
              meta["reference"]==214 and meta["flags"]==ref["flags"],"world and jobs")
        r.prev.old.seed(path)
        for j in jobs:
            commands=read(path/(j+"-pace233.csv.gz"))
            targets=pace.validate(commands,pace.d.ISLANDS[j[1]])
            rows,loop,stock,_,cover=r.one(path,j,second_positions=targets)
            check(stock["physical"]==40960 and not stock["native"],"warehouse")
            stats=by=None
            if n!=233:
                stats=read(path/(j+"-retry234.csv.gz"))
                check(len(stats)==(1152 if n==236 else 896),"tail")
                retry.validate(stats[:896],cover)
                check(all(v["step"]==t and min(v.values())>=0 and v["span"]>0 and
                          v["generation"]+v["sync"]==v["normal"]+v["waiting"]+v["exceptional"]
                          for t,v in enumerate(stats,1)),"tail identity")
                if n==236: by=activity(tables,path,j,stats)
                tail(tables,n,j,stats,by)
            ts=[]
            for i,(t,c,s,f) in enumerate(zip(loop,cover,commands,rows,strict=True)):
                bound=overlap(loop,i)
                work=t["span"]-t["idle"]-t["yield_ns"]
                check(t["unload_ns"]<=work and s["ns"]<=t["body"],"nested costs")
                check(t["task_n"]==t["task_matched"],"dispatch")
                v=dict(t,**{k:z for k,z in c.items() if k!="step"},**bound,
                       work=work,rest=work-t["unload_ns"],outside=work-t["body"]-t["engine"],
                       x=s["x"],command_ns=s["ns"],queue=f["queue"],player_park_lb=player_park(t),
                       refused=refused(t,c))
                if stats:
                    row=stats[i]
                    v.update(failed=row["generation"]+row["sync"],
                             **{k:row[k] for k in ("initial","eligible","removed")})
                ts.append(v)
                if bound["overlap_count"]:
                    tables["overlap"].append(dict(source=n,job=j,step=t["step"],matched=t["task_matched"],
                        max_age=t["task_wait_max"],total_age=t["task_delay"],**bound))
            aggregate(tables,n,j,ts,by)
            limits(tables,n,j,ts)
            witnesses(tables,n,j,ts)
            if stats and j[1]=="R": contrast(tables,n,j,ts)
    comparisons(tables)
    write(tables,out)


if __name__=="__main__":
    cli(report)
