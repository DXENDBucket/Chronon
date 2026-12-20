"""Replay actual deadlines, gate credits and observed side effects, without predicting a different arrival order."""
from bisect import bisect_left,bisect_right
from collections import Counter,defaultdict
import csv
import gzip
import budget249_runs as d
import handoff246_report as h
from handoff246_report import check,read,write,cli,r
from dispatch245_report import KINDS


def stages(rows):
    # Warm-up repeatedly resets #214; only the final zero opens the paid trial.
    start=max(i for i,v in enumerate(rows) if v["step"]==0)
    return rows[start+1:]


def budget(segments,ready,n,empty):
    """Run lengths include the final decision, even when Queue.poll itself returns null."""
    remaining=max(0,n-2000)
    allowed=forced=pos=0
    cursor=iter(ready)
    next_success=next(cursor,None)
    check(segments and all(size>0 and flag in (0,1) for size,flag in segments),"gate")
    for index,(size,flag) in enumerate(segments):
        final=index==len(segments)-1
        take=size-int(final)
        if flag:allowed+=take
        else:
            check(not take or remaining>=take,"unearned poll")
            forced+=take
        while next_success and next_success[0]<=pos+take:
            check(next_success[0]>pos,"ordinal")
            next_success.append(int(not flag))
            next_success=next(cursor,None)
        pos+=take
        remaining-=take
    check(next_success is None and bool(empty)==bool(flag or remaining>0),"gate exit")
    return allowed,forced,remaining


def drains(stream):
    run=None
    for v in stream:
        t,op,n,a,b=(v[k] for k in ("step","event","n","a","b"))
        check(op!=9,"unexpected sentinel")
        if op==1:
            check(run is None and n>=0 and a==max(0,n-2000),"initial credits")
            run=dict(t=t,n=n,ready=[],segments=[])
            continue
        check(run and t==run["t"],"scope")
        answers=run["ready"]
        if op==2:run["segments"].append((n,a))
        elif op==3:
            check((not answers or n>answers[-1][0]) and n>0 and a>0 and b>0,"identity or position")
            answers.append([n,a,b])
        elif op==5:
            check(len(answers[-1])==3 and n in (0,1,2),"chunk")
            answers[-1].extend([n,a,b])
        elif op==4:
            check(a in (0,1) and all(len(v)==6 for v in answers),"missing observation")
            normal,forced,left=budget(run["segments"],answers,run["n"],a)
            check(normal+forced==n and left==b,"count")
            yield run|dict(count=n,forced=forced,empty=a,normal=normal)
            run=None
        else:raise ValueError("event")
    check(run is None,"open gate")


def history(path,j):
    issue=defaultdict(list)
    callbacks=[]
    with gzip.open(path/(j+"-life236.csv.gz"),"rt",encoding="ascii") as f:
        next(f)
        for line in f:
            t,stamp,e,i,g,_,_,a,b,c=line.split(",")
            if e=="issue":
                seq=issue[int(i)]
                check(int(g)==len(seq)+1,"issuance")
                seq.append(int(stamp))
            if e=="begin":callbacks.clear()
            if e in ("ready","save","unload") and 1<=int(t)<=1536:
                callbacks.append((e,int(t),int(i),int(g),int(a)))
    return issue,callbacks


def effects(item,t,stream):
    _,i,g,shape,tests,calls,forced=item
    e,at,node,epoch,removed=next(stream)
    check((e,at,node,epoch)==("ready",t,i,g) and removed in (0,1),"wrong attempt")
    exists=bool(shape and removed)
    check(tests==2*exists and calls==(1234 if exists else 0),"side effects")
    accepted=unload=0
    if exists:
        e,at,node,epoch,accepted=next(stream)
        check((e,at,node,epoch)==("save",t,i,g) and accepted in (0,1),"save")
        if shape==2:
            check(next(stream)==("unload",t,i,g,1),"unload")
            unload=1
    return dict(removed=removed,save=int(exists),accepted=accepted,unload=unload,forced_ready=forced)


def queue(tables,j,path,trace):
    stream=stages(read(path/(j+"-budget.csv.gz")))
    check(stream.pop()==dict(step=1537,event=9,n=12,a=0,b=0),"agent closure")
    records=iter(trace)
    stats=read(path/(j+"-retry234.csv.gz"))
    windows=defaultdict(Counter)
    ticks=defaultdict(Counter)
    for q in drains(stream):
        t=q["t"]
        counter=ticks[t]
        counter.update(scopes=1,empty=q["empty"],budget_stop=1-q["empty"],
            allowed=q["normal"],forced=q["forced"],count=q["count"],ready=len(q["ready"]))
        counter["peak"]=max(counter["peak"],q["n"])
        for v in q["ready"]:
            effect=effects(v,t,records)
            counter.update(effect)
            if v[-1]:
                tables["forced"].append(dict(job=j,step=t,scope=counter["scopes"],initial=q["n"],
                    at=v[0],remaining=q["n"]-2000-v[0]+1,node=v[1],epoch=v[2],**effect))
    check(next(records,None) is None,"hidden effect")
    for i,row in enumerate(stats,1):
        count=ticks[i]
        check(count["ready"]==row["eligible"] and count["removed"]==row["removed"] and
              count["count"]==row["eligible"]+row["generation"]+row["sync"],"attempts")
        peak=count.pop("peak",0)
        w=windows[(i-1)//128]
        w.update(count)
        w["peak"]=max(w["peak"],peak)
    for stage,c in sorted(windows.items()):
        tables["budget"].append(dict(job=j,stage=stage,**{k:c[k] for k in
            "scopes peak empty budget_stop count allowed forced ready forced_ready removed save accepted unload".split()}))


def generations(tables,j,issue,jobs):
    summary=defaultdict(Counter)
    for item in jobs.values():
        epochs=issue[item["node"]]
        c=summary[item["kind"]]
        c["issued"]+=1
        for clk,label in (("receive","epoch"),("add","add_epoch"),("ask","ask_epoch"),("run","run_epoch")):
            lo=bisect_left(epochs,item[clk])
            hi=bisect_right(epochs,item[clk])
            check(lo<=item[label]<=hi,"holder epoch")
            c["tied"]+=int(lo!=hi)
        check(item["epoch"]<=item["add_epoch"]<=item["ask_epoch"]<=item["run_epoch"],"reversal")
        c["changed"]+=int(item["epoch"]!=item["run_epoch"])
        c["epochs"]=max(c["epochs"],item["run_epoch"]-item["epoch"])
    for k,v in sorted(summary.items()):tables["epochs"].append(dict(job=j,kind=KINDS[k],**v))

ARMS=("early","margin","already","joined","miss")


def transfer(v,jobs,batches):
    prior=jobs[v["prior"]]
    key=v["ch"],prior["batch"]
    before=batches[key]
    check(prior["ch"]==v["ch"] and before["last"]==v["step"] and
          prior["reply"]==before["last_reply"],"wrong preceding batch")
    after=batches.get((v["ch"],prior["batch"]+1))
    served=v["prior"]!=v["current"]
    immediate=after is not None and after["ordinal"]==before["ordinal"]+1
    if served:
        job=jobs[v["current"]]
        check(v["ok"] and job["ch"]==v["ch"] and job["called"]==v["step"] and
              job["batch"]==prior["batch"]+1 and job["run"]==after["first_run"],"wrong successor")
    same_tick=bool(immediate and after["first_step"]==v["step"])
    return dict(next_nonempty=int(immediate),direct=int(served and immediate),same_tick=int(same_tick),
        late=int(immediate and not same_tick),other_ok=int(v["ok"] and not served),
        wake=int(served and not immediate),false_B=int(not v["ok"]),entered=1)


def turns(tables,j,path,jobs,groups):
    batches={(v["ch"],v["batch"]):v for v in groups}
    for item in jobs.values():
        v=batches[item["ch"],item["batch"]]
        if item["run"]==v["first_run"]:v.update(first_step=item["called"],first_id=item["id"])
    periods=defaultdict(Counter)
    trace=read(path/(j+"-handoff.csv.gz"))
    sums=defaultdict(Counter)
    seen=set()
    examples=set()
    for v in stages(read(path/(j+"-turn.csv.gz"))):
        t,arm=v["step"],v["arm"]
        check(v["ok"] in (0,1) and 1<=arm<=5 and v["prior"] not in seen,"duplicate handoff")
        seen.add(v["prior"])
        check(v["extra"]>=v["left"]>=v["exit"],"clock")
        want=1 if v["normal"]>0 else 2 if v["extra"]<2_000_000 else 3
        check(min(3,arm)==want,"wrong time")
        if arm in (4,5):check(v["left"]>0,"crossed deadline before original invocation")
        row=transfer(v,jobs,batches)
        tag=ARMS[arm-1]
        if arm>=4:
            prev=jobs[v["prior"]]
            old=batches[v["ch"],prev["batch"]]
            nxt=batches.get((v["ch"],prev["batch"]+1))
            label=next(k for k in ("direct","wake","other_ok","false_B") if row[k])
            name=(t-1)//128,tag,label,row["next_nonempty"],row["same_tick"]
            if name not in examples:
                examples.add(name)
                tables["witness"].append(dict(job=j,stage=name[0],step=t,arm=tag,result=label,
                    prior=v["prior"],batch=old["batch"],poll=old["ordinal"],at_exit=v["current"],
                    next_poll=nxt["ordinal"] if nxt else -1,first=nxt["first_id"] if nxt else -1,
                    next_step=nxt["first_step"] if nxt else -1,direct=row["direct"],same_tick=row["same_tick"],
                    left_ns=v["left"],after_ns=v["exit"]))
        w=periods[(t-1)//128,tag]
        w.update(row)
        w["over_exit"]+=int(v["exit"]<=0<v["left"])
        w["least_margin_ns"]=min(w.get("least_margin_ns",v["left"]),v["left"])
        sums[t][tag]+=1
        sums[t][tag+"_ok"]+=v["ok"]
    for row in trace:
        for name in ARMS:
            for k in (name,name+"_ok"):check(sums[row["step"]][k]==row[k],"branch count")
    for (stage,tag),c in sorted(periods.items()):
        tables["turns"].append(dict(job=j,stage=stage,arm=tag,**c))


MASK=(1<<64)-1


def mix(key):
    k=key&MASK
    k=((k^(k>>30))*0xbf58476d1ce4e5b9)&MASK
    k=((k^(k>>27))*0x94d049bb133111eb)&MASK
    return k^(k>>31)


def positions(path,j,cover):
    groups=defaultdict(list)
    with gzip.open(path/(j+"-positions.csv.gz"),"rt",encoding="ascii") as f:
        for row in csv.DictReader(f):
            t,key,sim=map(int,(row["step"],row["key"],row["sim"]))
            check(1<=t<=768 and sim in (0,1),"step")
            groups[t].append((key,sim))
    results=[]
    for v in cover:
        items=groups[v["step"]]
        order=total=0
        for key,_ in items:
            k=mix(key)
            total+=k
            order=(order*0x100000001b3+k)&MASK
        check(total&MASK==v["footprint"]&MASK and order==v["order"]&MASK,"coordinate digest")
        check(len(items)==v["ticking"] and sum(sim for _,sim in items)==v["simulated"],"positions")
        results.append(items)
    return results


def signed(v):
    return (v&0x7fffffff)-(v&0x80000000)


def point(diff):
    if not diff:return "-"
    key=min(diff)
    return f"{signed(key)}/{signed(key>>32)}"


def compare(tables,off,on):
    for stage in range(6):
        for field in ("candidates","simulated"):
            counts=Counter()
            examples={}
            for idx in range(128*stage,128*stage+128):
                x,y=([key for key,sim in trial[idx] if field=="candidates" or sim] for trial in (off,on))
                a,b=Counter(x),Counter(y)
                counts.update(off=len(x),on=len(y),only_off=(a-b).total(),only_on=(b-a).total(),
                    order=int(x!=y),members=int(a!=b),same_size=int(len(x)==len(y) and a!=b))
                if a!=b and not examples:examples.update(first=idx+1,left=point(a-b),right=point(b-a))
            tables["places"].append(dict(stage=stage,metric=field,**counts,
                **(examples or dict(first=0,left="-",right="-"))))


def one(tables,path,j):
    def review(tables,j,jobs,batches):
        h.follow(tables,j,jobs,batches)
        turns(tables,j,path,jobs,batches)
        issue,trace=history(path,j)
        generations(tables,j,issue,jobs)
        queue(tables,j,path,trace)
    result=h.one(tables,path,j,review=review)
    return positions(path,j,result[-1])


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    files=r.names(d.JOBS)
    for j in d.JOBS:
        files+=[j+"-"+k+".csv.gz" for k in ("pace233","retry234","life236","dispatch","handoff",
                                             "budget","turn","positions")]+[j+"-mode.txt"]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    off,on=[one(tables,path,j) for j in d.JOBS]
    compare(tables,off,on)
    h.pairs(tables,d.JOBS)
    h.differences(tables,path,d.JOBS)
    write(tables,out)


if __name__=="__main__":cli(report)
