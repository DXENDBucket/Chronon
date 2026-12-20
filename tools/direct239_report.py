"""Rebuild queue consequences, including the late callback that commits a newer withdrawal."""
from collections import Counter,defaultdict
from statistics import mean
import direct239_runs as d
from retry234_report import prev,r,check,read,write,cli,validate


def tickets(tables,j,records,stats,data):
    counts=defaultdict(Counter)
    started={}
    commits={}
    all_done={}
    useful=[]
    finish=records[-1]
    check(finish["event"]==2 and finish["last"]==0,"close")
    n=total=order=0
    for v in records[:-1]:
        kind,i,t,k=v["event"],v["id"],v["step"],v["dispatch"]
        check(0<=t<=1153 and k>=order and v["open"]>=1,"order")
        order=k
        if kind==0:
            n+=1
            check(i==n==v["last"] and v["polls"]==v["removed"]==v["effect"]==0,"request")
            started[i]=v
            counts[t]["initial"]+=1
        else:
            check(kind==1 and i in started and i not in all_done and v["last"]>=i and
                  started[i]["pos"]==v["pos"]==started[v["last"]]["pos"] and
                  v["polls"]>0 and v["removed"] in (-1,1),"consumer")
            all_done[i]=v
            total+=v["polls"]
            counts[t]["eligible"]+=1
            counts[t]["attempts_at_finish"]+=v["polls"]
            if v["removed"]<0:
                check(v["effect"]==0,"effect without removal")
                continue
            check(v["effect"] in (0,1,2,5,6),"effects")
            counts[t]["removed"]+=1
            if v["effect"]>=4:counts[t]["unloading"]+=1
            if v["effect"]%4==2:counts[t]["accepted"]+=1
            if v["effect"]>0:counts[t]["saving"]+=1
            if i<v["last"]:
                counts[t]["won"]+=1
                commits[i]=(v,len(useful))
            useful.append(v)
    check(n==finish["id"]==len(all_done) and total==finish["dispatch"]==
          finish["polls"]+finish["removed"],"dispatch conservation")
    for t,s in enumerate(stats,1):
        check(all(counts[t][k]==s[k] for k in ("initial","eligible","removed")),"consumer counts "+str(t))
        if t<=768:check(counts[t]["unloading"]==data[t-1]["unloading"],"unload")
    witnessed=False
    for i,(v,p) in commits.items():
        newer=v["last"]
        w=all_done[newer]
        # Only compare occupied slots in the observed schedule. A changed schedule has no measured clock.
        between=[]
        for z in useful[p+1:]:
            if z["dispatch"]>=w["dispatch"]:break
            between.append(z)
        stable=[z for z in between if z["last"]==z["id"] and z["open"]==1 and z["effect"]%4==2]
        witness=v["effect"]%4==2 and v["open"]==2 and w["last"]==newer and w["removed"]<0 and bool(stable)
        if witness and not witnessed:
            for z in (v,stable[0],w):
                tables["witness"].append(dict(job=j,**z))
            witnessed=True
        tables["winners"].append(dict(job=j,old=i,new=newer,pos=v["pos"],start=started[i]["step"],
            again=started[newer]["step"],polls=v["polls"],commit=v["step"],effect=v["effect"],
            newer_end=w["step"],newer_removed=w["removed"],gap=w["dispatch"]-v["dispatch"],
            between=len(between),fresh_writes=len(stable),inversion=int(witness),
            intervening_saves=sum(z["effect"]>0 for z in between),
            intervening_unloads=sum(z["effect"]>=4 for z in between)))
    tables["tickets"].append(dict(job=j,initial=n,attempts=total,plain=finish["polls"],other=finish["removed"],
        first_wins=len(commits),old_saved=sum(v["effect"]>0 for v,_ in commits.values()),
        old_unloaded=sum(v["effect"]>=4 for v,_ in commits.values()),
        last=max((s["step"] for s in stats if s["generation"]+s["sync"]),default=0),
        **{k:sum(c[k] for c in counts.values()) for k in ("removed","saving","accepted","unloading")}))
    return counts


def one(tables,path,j):
    audit=j[2]=="D"
    live=j[1]=="A"
    text=(path/(j+"-mode.txt")).read_text(encoding="ascii").splitlines()
    mode=f"DIRECT measured {str(live).lower()} {str(audit).lower()} {6 if audit else 2 if live else 0}"
    expect=["RETRY measured 768","RETRY tail 384"] if audit else []
    markers=[x for x in text if not x.startswith("COVER site ")]
    check(markers==[mode,*expect,"DIRECT tail 384"] and (audit or markers==text),"intervention")
    commands=read(path/(j+"-pace233.csv.gz"))
    targets=prev.validate(commands,2 if j[2]=="H" else 8)
    result=r.one(path,j,quiet=not audit,second_positions=targets)
    rows,loop,_,_,data=result
    check(all(t["ns"]<=p["body"] for t,p in zip(commands,loop,strict=True)),"command scope")
    check(sum(v["probes"] for v in rows)==18816*96,"work")
    r.summarize(tables,j,result,default_space=False)
    tail=read(path/(j+"-tail239.csv.gz"))
    check(len(tail)==384 and all(x["tail"]==n and x["span"]>0 and x["alloc"]>=0
          for n,x in enumerate(tail,1)),"tail")
    stats=[]
    if audit:
        stats=read(path/(j+"-retry234.csv.gz"))
        validate(stats[:896],data)
        check(len(stats)==1152 and all(v["step"]==t and min(v.values())>=0 and v["span"]>0 and
              v["generation"]+v["sync"]==v["normal"]+v["waiting"]+v["exceptional"]
              for t,v in enumerate(stats,1)),"extended")
        counts=tickets(tables,j,read(path/(j+"-tags239.csv.gz")),stats,data)
    for w in range(3):
        sl=slice(w*128,w*128+128)
        tables["tail"].append(dict(job=j,stage=w+6,wall_ms=sum(v["span"] for v in tail[sl])/1e6,
            alloc=sum(v["alloc"] for v in tail[sl]),
            failures=sum(x["generation"]+x["sync"] for x in stats[768:][sl]) if audit else "",
            removed=sum(x["removed"] for x in stats[768:][sl]) if audit else ""))
    full=list(r.prev.costs(rows,loop))
    for start in range(0,len(loop),32):
        period=loop[start:start+32]
        actual=full[start:start+32]
        tables["windows"].append(dict(job=j,first=start+1,last=start+32,
            span_ms=sum(t["wall"] for t in actual)/1e6,
            unload_ms=sum(t["unload_ns"] for t in period)/1e6,alloc=sum(t["alloc"] for t in period),
            high=sum(t["unload_ns"]>30_000_000 for t in period),
            last_high=max((t["step"] for t in period if t["unload_ns"]>30_000_000),default=0),
            output=sum(t["sent"] for t in rows[start:start+32]),
            bytes_out=sum(t["byte_out"] for t in period),
            peak_ordinary_wait_ns=max(t["task_wait_max"] for t in period)))
    for w in range(6):
        sl=slice(w*128,w*128+128)
        t=loop[sl]
        line=r.prev.f.timing(j,"w"+str(w),"all",full[sl])
        s=stats[sl]
        gates=[sum(v["wall"] for v in full[sl][e:e+32]) for e in range(0,128,32)]
        tables["ramp"].append(dict(**line,stage=w,audit=int(audit),calls=sum(bool(x["ns"]) for x in commands[sl]),
            groups_over=sum(v>1600000000 for v in gates),sustained=int(min(gates)>1600000000),
            **{k:sum(x[k] for x in t) for k in ("cycles","byte_in","byte_out","queued","task_matched","task_delay")},
            oldest_ns=max(x["task_wait_max"] for x in t),
            **{k+"_us":mean(x[k+"_ns"] for x in t)/1000 for k in ("task","unload","chunks","save")},
            **{k:sum(x[k] for x in s) if audit else "" for k in ("initial","generation","sync","eligible","removed")},
            **{k:sum(x[k] for x in data[sl]) if audit else "" for k in
               ("simulated","draws","ready","sent","promoted","unloading","saveChecks")},
            **{k:sum(counts[u][k] for u in range(w*128+1,w*128+129)) if audit else ""
               for k in ("accepted","saving","won")}))
    return result


def report(root,out):
    path=root/"runs"
    tables=defaultdict(list)
    files=r.names(d.JOBS)
    for j in d.JOBS:
        if j[2]!="D":files.remove(j+"-cover.csv.gz")
        else:files+= [j+"-"+s+".csv.gz" for s in ("tags239","retry234")]
        files+= [j+"-mode.txt",j+"-pace233.csv.gz",j+"-tail239.csv.gz"]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    table={(v["job"],v["scene"]):v for v in tables["ramp"]}
    table.update({(v["job"],"all"):v for v in tables["timing"]
                  if v["part"]==v["scene"]=="all" and v["scope"]=="loop"})
    for before,after in zip(d.JOBS[::2],d.JOBS[1::2],strict=True):
        check(before[0]+before[2:]==after[0]+after[2:] and before[1]!=after[1],"pair")
        a,b=sorted((before,after))
        for scope in ["all",*(f"w{w}" for w in range(6))]:
            live,off=table[a,scope],table[b,scope]
            check(live["n"]==off["n"] and live["checks"]==off["checks"],"work")
            line=dict(pair=a[0]+a[2:],order=before[1]+after[1],scope=scope,
                off=off["mean_us"],live=live["mean_us"],pct=100*(live["mean_us"]/off["mean_us"]-1),
                alloc_pct=100*(live["alloc_B"]/off["alloc_B"]-1))
            for key in ("mean_us","p50_us","p95_us","p99_us","over50","alloc_B","cpu_us"):
                line[key]=live[key]-off[key]
            tables["pairs"].append(line)
    write(tables,out)


if __name__=="__main__":cli(report)
