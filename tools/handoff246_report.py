"""Classify actual poll opportunities; never count an accepted task as completed work."""
from collections import defaultdict
import handoff246_runs as d
import dispatch245_report as prior
from dispatch245_report import r,check,read,write,cli


def gates(tables,j,rows):
    check(len(rows)==1536,"tail")
    active=j[1]=="A"
    fields=("early","margin","already","joined","miss")
    for i,row in enumerate(rows,1):
        check(row["step"]==i and min(row.values())>=0,"time")
        check(row["feedback"]==sum(row[s] for s in fields)+row["lost"],"missing feedback")
        check(all(row[s]>=row[s+"_ok"] for s in fields),"poll")
        check(sum(row[s+"_ok"] for s in fields)<=row["ok"]<=row["checks"],"poll count")
        check(row["max_ns"]<=row["spin_ns"] and
              (active and row["joined"]+row["miss"] or not row["spin_ns"]),"unexpected delay")
    for s in range(12):
        a=rows[s*128:(s+1)*128]
        tables["gates"].append(dict(job=j,stage=s,**{k:(max if k=="max_ns" else sum)(q[k] for q in a)
                for k in a[0] if k!="step"},engaged=sum(v["joined"]+v["miss"]>0 for v in a)))


def pressure(tables,j,result):
    rows,loop,_,_,obs=result
    costs=r.prev.costs(rows,loop)
    costs=list(costs)
    check(sum(v["sent"] for v in rows)==40960 and sum(v["probes"] for v in rows)==18816*96,"paid work")
    for w in range(6):
        sl=slice(128*w,128*w+128)
        group=loop[sl]
        row=r.prev.f.timing(j,"w"+str(w),"all",costs[sl])
        tables["pressure"].append(dict(**row,stage=w,send_B=sum(v["byte_out"] for v in group),
             cycles=sum(v["cycles"] for v in group)/128,payload_B=sum(v["payload"] for v in rows[sl]),
             delivered=sum(v["sent"] for v in rows[sl]),span_us=sum(v["span"] for v in group)/128000,
             outside_us=sum(c["wall"]-v["wall"] for c,v in zip(costs[sl],rows[sl]))/128000,
             recv_B=sum(v["byte_in"] for v in group),max_wait_ns=max(v["task_wait_max"] for v in group),
             unload_us=sum(v["unload_ns"] for v in group)/128000,
             parked_us=sum(v["park_ns"]-v["idle"] for v in group)/128000,
             last_unload30=max((v["step"] for v in group if v["unload_ns"]>30_000_000),default=0),
             **({k:sum(v[k] for v in obs[sl]) for k in
                 ("simulated","submitted","sent","unloading","saveChecks","ready","promoted")} if obs else {})))


def differences(tables,path,order,*,cover=True):
    jobs=list(zip(order[::2],order[1::2],strict=True))
    for mode in "AB":
        same=[j for j in order if j[1:]==mode+"RM"]
        jobs.extend(zip(same,same[1:]))
    for x,y in jobs:
        a,b=[read(path/(j+".csv.gz")) for j in (x,y)]
        # Work and ordered event folds only. Wall time, absolute game time and queued host work vary.
        for p,q in zip(a,b,strict=True):
            check(all(p[k]==q[k] for k in p if k not in
                      "time begin wall cpu alloc heap queue host engine cycles topology".split()),"factory history")
        if not cover:continue
        a,b=[read(path/(j+"-cover.csv.gz")) for j in (x,y)]
        for k in ("simulated","footprint","order","block","fluid","rain","ready","sent","promoted","unloading"):
            for lo,hi in ((0,768),(640,768)):
                diff=[t for t in range(lo,hi) if a[t][k]!=b[t][k]]
                i=diff[0] if diff else None
                tables["differences"].append(dict(first=x,second=y,metric=k,start=lo+1,n=hi-lo,
                    different=len(diff),step=i+1 if diff else 0,left=a[i][k] if diff else 0,right=b[i][k] if diff else 0))


def pairs(tables,order):
    by={(v["job"],v["scene"]):v for v in tables["pressure"]}
    by.update({(v["job"],"all"):v for v in tables["timing"]
               if v["scope"]=="loop" and v["scene"]==v["part"]=="all"})
    for first,second in zip(order[::2],order[1::2],strict=True):
        a,b=sorted([first,second])
        check(a[1]=="A" and b[1]=="B" and a[:1]+a[2:]==b[:1]+b[2:],"pairing")
        for scope in ("all","w0","w1","w2","w3","w4","w5"):
            u,v=by[a,scope],by[b,scope]
            check(u["n"]==v["n"] and u["checks"]==v["checks"],"work")
            tables["pairs"].append(dict(pair=a[:1]+a[2:],order=first[1]+second[1],scope=scope,
                off=v["mean_us"],live=u["mean_us"],pct=100*(u["mean_us"]/v["mean_us"]-1),
                **{k:u[k]-v[k] for k in ("mean_us","p50_us","p95_us","p99_us","over50","alloc_B","cpu_us")}))


def follow(tables,j,jobs,batches):
    # At a cut, distinguish waiting to be chosen from waiting for a real acknowledgement.
    start=defaultdict(list)
    end=defaultdict(list)
    for v in jobs.values():
        start[v["added"]].append(v)
        end[v["answered"]].append(v)
    pending={}
    for step in range(-1,1538):
        for v in start[step]: pending[v["id"]]=v
        for v in end[step]: del pending[v["id"]]
        if step<1 or step%128 and step!=1537:continue
        waiting=[v for v in pending.values() if v["chosen"]>step]
        first=min(waiting,key=lambda v:v["add"],default=None)
        tables["debt"].append(dict(job=j,step=step,waiting=len(waiting),inflight=len(pending)-len(waiting),
            from_input=sum(v["added"]<=768 for v in pending.values()),oldest=first["id"] if first else 0,
            age=step-first["added"] if first else 0,kind=prior.KINDS[first["kind"]] if first else "-",
            full=sum(v["kind"]==0 for v in waiting)))
    check(not pending,"missing replies")
    group=[v for v in jobs.values() if 1<=v["added"]<=768]
    tables["progress"].append(dict(job=j,added=len(group),full=sum(v["kind"]==0 for v in group),
        last_pick=max(v["chosen"] for v in group),last_ack=max(v["answered"] for v in group),
        last_post_ack=max(v["answered"] for v in jobs.values() if v["added"]<=1536),
        longest_ns=max(v["pick"]-v["add"] for v in group),
        max_age=max(v["chosen"]-v["added"] for v in group),
        last_batch=max(b["last"] for b in batches if b["t"]<=1536)))


def one(tables,path,j,*,review=follow):
    mode="HANDOFF "+str(j[1]=="A").lower()+" true 8 3"
    check((path/(j+"-mode.txt")).read_text(encoding="ascii").strip()==mode,"mode")
    result=prior.one(tables,path,j,review=review)
    gates(tables,j,read(path/(j+"-handoff.csv.gz")))
    pressure(tables,j,result)
    return result


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    files=r.names(d.JOBS)
    for j in d.JOBS:
        files+=[j+"-"+k+".csv.gz" for k in ("pace233","retry234","life236","dispatch","handoff")]+[j+"-mode.txt"]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    pairs(tables,d.JOBS)
    differences(tables,path,d.JOBS)
    write(tables,out)


if __name__=="__main__":cli(report)
