"""Replay journal inputs, recompute online decisions and account for all background jobs."""
import argparse
from collections import Counter,defaultdict
from functools import lru_cache
import json
from pathlib import Path
from statistics import fmean
import zlib

import fold_report as prior
import schedule_runs as run
from fold_report import PERIOD,describe,require,rows,save

SCENES=("ring","hot","pairs","cold")
SIZES=(240,40,240,480)
ARMS=("end","eager","quiet","history")
FORKS=8
CLOCK=("elapsed","tail","front","decode","join","export","worker","wasted","work","schedule","response","queue")
WINDOW=("elapsed","tail","front","decode","join","export","worker","wasted","cpu","background_cpu","alloc","heap",
        "attempts","refused","cancelled","stale","hits","fallback","compressions","high_jobs","high_slots",
        "high_bytes","miss","lag","gc_count","gc_ms","journal","output")
BATCH=("response","queue","work","schedule","jobs","prior","cpu","alloc")


def order(plan):
    result=[]
    for block in plan.split(","):
        s,arms=block.split("-")
        require(sorted(arms)==list("0123"),"arm coverage")
        result.extend((int(s),int(a)) for a in arms)
    require(len(result)==20 and sorted(s for s,a in result[4:] if a==0)==list(range(4)),"scenario coverage")
    return result


def provenance(root):
    m=json.loads((root/"manifest.json").read_text())
    ref=prior.provenance(run.previous.EXP/"runs")
    require(m["sources"]==run.sources() and all(m[k]==ref[k] for k in
            ("flags","input","region","libraries","java","javac")),"environment")
    extra={"Spec39","Spec39$Packer","Spec39$Job","SpecCheck","Schedule39"}
    require(ref["classes"].items()<=m["classes"].items() and
            m["classes"].keys()-ref["classes"].keys()=={k+".class" for k in extra},"classes")
    names=[f"{f}/{k}" for f in range(FORKS) for k in
           ("windows.csv","jobs.csv","ticks.csv","0.wal","1.wal","2.wal","3.wal")]
    require(m["files"]=={k:run.lab.digest(root/k) for k in names},"raw files")
    require(m["guards"]==run.GUARD and len(m["runs"])==FORKS and
            len({x["check"] for x in m["runs"]})==1,"forks")
    for f,r in enumerate(m["runs"]):
        require(r["fork"]==f and r["order"]==run.order(f) and r["check"].startswith("SCHEDULE_OK 16 48 "),"plan")
    return m


def inspect(base,table,f,s,log,packed):
    n=SIZES[s]
    if s!=2:
        ref=run.previous.EXP/"runs"/str(f)/f"{n}.wal"
        require(log==ref.read_bytes(),"changed repeat input")
    frames=prior.previous.replay(base,log,[40]*12)
    latest={}
    keys=[]
    for t,(_,changes) in enumerate(frames):
        keys.append(list(changes))
        for j,(slot,data) in enumerate(changes.items()):
            pos=(t//2*40+j) if s==2 else (40*t+j)%n
            row=table[(pos+(0 if n==480 else f*200))%480]
            version=t%2+1 if s==2 else 1+(40*t+j)//n
            raw=bytearray(row["old"])
            c,l=row["count_at"],row["last_at"]
            raw[c:c+4]=(row["before"]+version).to_bytes(4,"big")
            raw[l:l+8]=(261+t).to_bytes(8,"big")
            require(row["slot"]==slot and data==raw,"wrong intermediate state")
            latest[slot]=(version,t)
    require(len(latest)==n,"slot coverage")
    return dict(keys=keys,sha=run.fixture.sha(log),sizes=[q[0] for q in frames],
                output=sum(packed(slot,*v)+8197 for slot,v in latest.items()))


def expected(keys,arm):
    # Independent formulation using per-slot update sequences for validation only.
    history=defaultdict(list)
    for t,group in enumerate(keys,1):
        for slot in group:
            history[slot].append(t)
    offers={}
    for slot,seq in history.items():
        for i,v in enumerate(seq):
            if arm==0 or (arm==3 and not i):
                continue
            if arm==1 or (arm==3 and v-seq[i-1]>1):
                offers[slot,v]=v
            elif v<len(keys) and (i+1==len(seq) or seq[i+1]>v+1):
                offers[slot,v]=v+1
    return offers,{slot:v[-1] for slot,v in history.items()}


def work(keys,a,events,ticks,joined):
    offers,latest=expected(keys,a)
    require(len(offers)==len(events),"attempt count")
    counts=Counter()
    prior_end=0
    elapsed=wasted=0
    for x in events:
        k,v,d=x["slot"],x["version"],x["offered"]
        require(offers.pop((k,v),None)==d,"unexpected offer")
        status=x["outcome"]
        require(status in (1,2,3,4),"failed or invalid output")
        counts[status]+=1
        b,e=x["begin"],x["end"]
        if status in (1,2):
            require(b==e==0 and (status==1 or v<latest[k]),"wrong cancellation")
        else:
            require(prior_end<=b<=e<=joined and b>=ticks[d-1]["forced"],"job clock")
            require((v==latest[k])==(status==4),"stale version published")
            elapsed+=e-b
            if status==3:
                wasted+=e-b
            prior_end=e
    fallback=len(latest)-counts[4]
    require(not offers and fallback>=0,"selection")
    return dict(attempts=len(events),refused=counts[1],cancelled=counts[2],stale=counts[3],hits=counts[4],
                fallback=fallback,compressions=len(latest)+counts[3],worker=elapsed,wasted=wasted)


def window(f,w,s,a,r,trace,b,events):
    require((r["window"],r["scenario"],r["arm"])==(w,s,a) and len(b)==12,"trial")
    require((r["sha256"],r["writes"],r["bytes"])==(trace["sha"],SIZES[s],trace["output"]),"output")
    times=[r[k] for k in ("setup","anchor","closed","decoded","joined","opened","end")]
    require(times==sorted(times),"window clock")
    setup,anchor,closed,decoded,joined,opened,end=times
    prev=anchor
    ticks=[]
    for i,x in enumerate(b):
        due,wait,start,encoded,forced,ack=(x[k] for k in ("due","wait_begin","start","encoded","forced","ack"))
        require(x["window"]==w and x["tick"]==i and x["bytes"]==trace["sizes"][i],"frame")
        require(due==anchor+PERIOD*i<=start and prev<=wait<=start<=encoded<=forced<=ack<=closed,"tick clock")
        require(0<=x["jobs"]<=r["high_jobs"] and min(x["cpu"],x["alloc"],x["wait_cpu"])>=0,"counters")
        ticks.append(dict(fork=f,window=w,scenario=s,arm=a,tick=i,response=ack-due,queue=start-due,work=ack-start,
                          schedule=ack-forced,jobs=x["jobs"],prior=sum(y["ack"]>due for y in b[:i]),
                          cpu=x["cpu"],alloc=x["alloc"]))
        prev=ack
    require(r["high_jobs"]<=64 and r["high_slots"]<=256 and r["high_bytes"]<=16*1024**2,"bounds")
    stats=work(trace["keys"],a,events,b,joined)
    active=end-setup-sum(x["start"]-x["wait_begin"] for x in b)
    cpu=r["cpu"]-sum(x["wait_cpu"] for x in b)+r["worker_cpu"]
    cost=dict(fork=f,window=w,scenario=s,arm=a,elapsed=end-setup,tail=end-prev,front=active,decode=decoded-closed,
              join=joined-decoded,export=end-joined,cpu=cpu,background_cpu=r["worker_cpu"],
              alloc=r["alloc"]+r["worker_alloc"],heap=r["heap"],high_jobs=r["high_jobs"],high_slots=r["high_slots"],
              high_bytes=r["high_bytes"],miss=sum(x["response"]>PERIOD for x in ticks),lag=max(x["prior"] for x in ticks),
              gc_count=r["gc_count"],gc_ms=r["gc_ms"],journal=sum(trace["sizes"]),output=trace["output"],**stats)
    require(min(cost[k] for k in WINDOW)>=0 and stats["worker"]<=joined-anchor,"accounting")
    return ticks,cost


def aggregate(ticks,windows):
    summary=[]
    pairs=[]
    effects=[]
    for s in range(4):
        sel=[x for x in windows if x["scenario"]==s]
        index={(x["fork"],x["arm"]):x for x in sel}
        require(len(index)==len(sel)==FORKS*4,"coverage")
        for a in range(4):
            for name,table,keys,n in (("tick",ticks,BATCH,12),("window",sel,WINDOW,1)):
                rows0=[x for x in table if x["scenario"]==s and x["arm"]==a]
                require(len(rows0)==n*FORKS,"sample size")
                for k in keys:
                    v=[x[k] for x in rows0]
                    summary.append(dict(scene=SCENES[s],policy=ARMS[a],kind=name,metric=k,**describe(v),
                                        over50=sum(x>PERIOD for x in v) if k in CLOCK else None))
        for a,b in ((0,1),(0,2),(0,3),(1,2),(1,3),(2,3)):
            for k in ("elapsed","tail","cpu","alloc","miss"):
                p=[]
                for f in range(FORKS):
                    x,y=index[f,a],index[f,b]
                    p.append(dict(scenario=s,ref=a,trial=b,metric=k,fork=f,first=int(y["window"]<x["window"]),
                                  baseline=x[k],candidate=y[k],delta=y[k]-x[k]))
                pairs.extend(p)
                d=[x["delta"] for x in p]
                effects.append(dict(scene=SCENES[s],ref=ARMS[a],trial=ARMS[b],metric=k,**describe(d),
                                    lower=sum(q<0 for q in d),first=fmean(x["delta"] for x in p if x["first"]),
                                    second=fmean(x["delta"] for x in p if not x["first"]),
                                    omit_min=(sum(d)-max(d))/(FORKS-1),omit_max=(sum(d)-min(d))/(FORKS-1)))
    return summary,pairs,effects


def report(source,out):
    root=source/"runs"
    m=provenance(root)
    base,table=prior.inputs()
    by_slot={r["slot"]:r for r in table}

    @lru_cache(None)
    def packed(slot,version,t):
        row=by_slot[slot]
        raw=bytearray(row["old"])
        c,l=row["count_at"],row["last_at"]
        raw[c:c+4]=(row["before"]+version).to_bytes(4,"big")
        raw[l:l+8]=(261+t).to_bytes(8,"big")
        return len(zlib.compress(raw))

    ticks=[]
    windows=[]
    for f,info in enumerate(m["runs"]):
        folder=root/str(f)
        traces=[inspect(base,table,f,s,(folder/f"{s}.wal").read_bytes(),packed) for s in range(4)]
        raw=rows(folder/"ticks.csv")
        costs=rows(folder/"windows.csv")
        jobs=defaultdict(list)
        for job in rows(folder/"jobs.csv"):
            require(-4<=job["window"]<16,"job window")
            jobs[job["window"]].append(job)
        require(len(raw)==240 and len(costs)==20,"trial count")
        for i,(s,a) in enumerate(order(info["order"])):
            batch,cost=window(f,i-4,s,a,costs[i],traces[s],raw[i*12:i*12+12],jobs[i-4])
            if i:
                require(costs[i-1]["end"]<=costs[i]["setup"],"concurrent windows")
            if i>=4:
                ticks.extend(batch)
                windows.append(cost)
    summary,pairs,effects=aggregate(ticks,windows)
    out.mkdir(parents=True,exist_ok=True)
    for k,v in (("ticks",ticks),("windows",windows),("summary",summary),("pairs",pairs),("effects",effects)):
        save(out,k,v)
    view=Path(__file__).with_name("schedule_view.html").read_text(encoding="utf8")
    (out/"schedule.html").write_text(view.replace("__DATA__",json.dumps(windows,separators=(",",":"))),
                                     encoding="utf8",newline="\n")
    print(f"Verified {len(windows)} windows, {len(ticks)} confirmations, {sum(x['attempts'] for x in windows)} offers")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.source,args.output)
