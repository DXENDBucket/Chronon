"""Replay the effective main-thread priority queues and the actual replies in #245."""
from collections import Counter, defaultdict
import gzip
import dispatch245_runs as d
import pace233_runs as pace
import full243_report as prior
from full243_report import r,check,cli,write,read,validate,observe,replay

CLOSE=1537
KINDS=("full","accessible","ticking")


def key(x,z):
    return (z<<32)+(x&0xffffffff)


class Port:
    def __init__(self):
        self.levels=defaultdict(dict)
        self.state="idle"
        self.wake=None
        self.batch=None
        self.members=[]
        self.num=0
        self.polls=0
        self.pending=0

    def priority(self):
        return min((rank for rank,v in self.levels.items() if v),default=None)

    def move(self,k,a,b,n,t):
        bucket=self.levels[a].pop(k)
        check(n==len(bucket),"wrong moved bucket")
        self.levels[b].setdefault(k,[]).extend(bucket)
        for item in bucket:
            item["moves"]+=1
            item["equal_moves"]+=int(a==b)
            item["rank"]=b
            if not item["kind"]:item["ranks"].append((self.num,t,b))
            item["moved"]=t

    def choose(self,k,rank,n,ns,t):
        check(self.state=="poll" and self.priority()==rank,"priority")
        group=self.levels[rank]
        check(next(iter(group))==k,"FIFO order")
        bucket=group.pop(k)
        check(n==len(bucket),"incomplete batch")
        self.num+=1
        self.pending-=n
        self.state="dispatch"
        self.members=bucket
        self.packed=self.sent=0
        self.batch=dict(poll=self.polled,ordinal=self.polls,pick=ns,t=t,rank=rank,size=n,batch=self.num,
                        schedule=self.wake,earliest=min(v["add"] for v in bucket),
                        kind=sum(1<<i for i in {v["kind"] for v in bucket}))
        for item in bucket:
            item.update(batch=self.num,pick=ns,chosen=t)
        return bucket


def parse(stream,close=CLOSE):
    jobs={}
    ports={}
    times=defaultdict(Counter)
    batches=[]
    clock=0
    step=-1
    fields=("origin","receive","add","pick","ask","wrap","send","run","reply","ack","done")
    ended=False
    for line in stream:
        ts,stamp,target,event,i,a,b,c=line.split(",")
        t,ns,ch,i,a,b,c=map(int,(ts,stamp,target,i,a,b,c))
        check(not ended and clock<=ns and step<=t<=close,"trace time")
        step,clock=t,ns
        if event=="bind":
            check(ch not in ports,"rebind")
            ports[ch]=Port()
            continue
        if event=="origin":
            check(i==len(jobs)+1 and 0<=a<=2 and bool(b)==(a==0),"origin")
            jobs[i]=dict(id=i,kind=a,full=b,node=c,origin=ns,posted=t,moves=0,equal_moves=0,moved=-1)
            continue
        if event=="end":
            check(not a and not b and c==len(ports) and i==len(jobs),"open messages")
            ended=True
            continue
        p=ports[ch]
        z=times[ch,t]
        if event=="receive":
            v=jobs[i]
            check("receive" not in v,"duplicate")
            v.update(ch=ch,receive=ns,key=key(a,b),x=a,z=b,epoch=c)
        elif event=="add":
            v=jobs[i]
            check("add" not in v and v["ch"]==ch,"double registration")
            v.update(add=ns,added=t,initial=a,rank=a,add_epoch=b)
            if not v["kind"]:v["ranks"]=[(p.num,t,a)]
            p.levels[a].setdefault(v["key"],[]).append(v)
            p.pending+=1
            z["peak"]=max(z["peak"],p.pending)
            z["add"]+=1
        elif event=="move":
            p.move(i,a,b,c,t)
            z["moved"]+=c
        elif event=="schedule":
            check(p.state in ("idle","all"),"unearned poll")
            p.state="scheduled"
            p.wake=ns
        elif event=="poll":
            check(p.state=="scheduled","no wake")
            p.polls+=1
            p.polled=ns
            p.state="poll"
            z["poll"]+=1
        elif event=="empty":
            check(p.state=="poll" and not p.pending and p.priority() is None,"false idle")
            p.state="idle"
            z["empty"]+=1
        elif event=="pick":
            p.choose(i,a,b,ns,t)
            z["pick"]+=1
            z["best"]=min(z.get("best",a),a)
            z["worst"]=max(z.get("worst",a),a)
        elif event=="ask":
            check(p.state=="dispatch" and p.packed==p.sent and p.members[p.packed]["id"]==i,"batch order")
            jobs[i].update(ask=ns,ask_epoch=a)
            p.packed+=1
        elif event=="send":
            check(p.state=="dispatch" and p.packed==p.sent+1,"dispatch")
            v=p.members[p.sent]
            check("wrap" in v,"not wrapped")
            v["send"]=ns
            p.sent+=1
            z[KINDS[v["kind"]]]+=1
        elif event in ("wrap","run","reply","ack","done"):
            v=jobs[i]
            check(ch==v["ch"] and event not in v and fields[fields.index(event)-1] in v,"sequence "+event)
            v[event]=ns
            if event=="run":v.update(called=t,run_epoch=a)
            if event=="ack":v["answered"]=t
        elif event=="listen":
            check(p.state=="dispatch" and p.sent==len(p.members),"registration")
            p.batch["listen"]=ns
            p.state="listen"
        elif event=="all":
            check(p.state=="listen" and all("ack" in v for v in p.members),"early completion")
            p.batch.update(ch=ch,ack=max(v["ack"] for v in p.members),all=ns,last=t,
                           first_run=min(v["run"] for v in p.members),last_reply=max(v["reply"] for v in p.members))
            batches.append(p.batch)
            z["all"]+=1
            p.state="all"
        else:raise ValueError(event)
        z["end"]=p.pending
    check(ended and all(not p.pending and p.state=="idle" for p in ports.values()),"channel not drained")
    for v in jobs.values():
        stamps=[v[k] for k in fields]
        check(stamps==sorted(stamps),"timestamp sequence")
    return jobs,times,batches


def raw(path,j):
    with gzip.open(path/(j+"-dispatch.csv.gz"),"rt",encoding="ascii") as stream:
        check(next(stream).strip()=="step,ns,ch,event,id,a,b,c","header")
        return parse(stream)

def gaps(tables,j,jobs,mapped,batches,close=CLOSE):
    stream=defaultdict(list)
    for b in batches:
        stream[b["ch"]].append(b)
    linked={v["work"]:v for v in tables["crossing"] if v["job"]==j and v["unique"]}
    for i,v in mapped.items():
        if not (v["added"]<=640<v["chosen"] or i in linked or v["pick"]-v["add"]>=10**9):continue
        q=linked.get(i,{})
        ranks=v["ranks"]
        values=stream[v["ch"]]
        stop=v["batch"]-1
        check(values[stop]["pick"]==v["pick"],"batch number")
        overlap=behind=higher=equal=newer=last=0
        counts=Counter()
        for (a,t,rank),(b,_,_) in zip(ranks,ranks[1:]+[(stop,0,0)]):
            for winner in values[a:b]:
                check(winner["rank"]<=rank,"bypassed")
                higher+=int(winner["rank"]<rank)
                equal+=int(winner["rank"]==rank)
                newer+=int(winner["earliest"]>v["add"])
                if 641<=winner["t"]<=768:
                    counts["higher" if winner["rank"]<rank else "equal"]+=1
                    counts[rank]+=1
        # Partition registration-to-pop into previous batch vs open scheduling time.
        for prev in values[max(0,ranks[0][0]-1):stop]:
            dur=max(0,min(prev["all"],v["pick"])-max(prev["pick"],v["add"]))
            overlap+=dur
            if prev["pick"]<=v["add"]:behind+=dur
            if dur:last=max(last,dur)
        delay=v["pick"]-v["add"]
        check(overlap<=delay and higher+equal==stop-ranks[0][0],"blocking partition")
        tables["opportunities"].append(dict(job=j,work=i,source=v["node"],ch=v["ch"],epoch=v["epoch"],
            added=v["added"],chosen=v["chosen"],first=v["initial"],final=v["rank"],moves=v["moves"],
            same=v["equal_moves"],blocked_at_add_ns=behind,batches_ns=overlap,open_ns=delay-overlap,
            longest_batch_ns=last,higher=higher,equal=equal,newer=newer,
            high5=counts["higher"],equal5=counts["equal"],
            ranks5=" ".join(str(k)+"="+str(counts[k]) for k in sorted(k for k in counts if isinstance(k,int))),
            task=q.get("task",-1),cancel=q.get("cancel",-1),resume=q.get("resumed",-1),run_epoch=v["run_epoch"]))
    for ch,ordered in stream.items():
        for s in range((close-1)//128):
            selected=[u for u in ordered if (u["t"]-1)//128==s]
            if not selected:continue
            tables["kinds"].extend(dict(job=j,ch=ch,stage=s,rank=rank,mask=k,n=n) for (rank,k),n in
                                   sorted(Counter((b["rank"],b["kind"]) for b in selected).items()))


def summarize(tables,j,jobs,times,batches,work,close=CLOSE):
    full={v["work"]:v for group in work.values() for v in group}
    mapped={}
    paths=defaultdict(list)
    for v in jobs.values():
        if v["kind"]==0:
            u=full[v["full"]]
            check((u["source"],u["x"],u["z"])==(v["node"],v["x"],v["z"]) and
                  u["start_ns"]<=v["origin"]<=v["ask"]<=u["start_ns"]+u["sort_ns"]<=v["send"]
                  and v["done"]<=u["start_ns"]+u["span_ns"],"FULL association")
            check(v["full"] not in mapped,"duplicate full")
            mapped[v["full"]]=v
        if v["posted"]>0:paths[v["ch"],(v["posted"]-1)//128,v["kind"]].append(v)
    check(mapped.keys()==full.keys(),"unobserved FULL")
    per=defaultdict(list)
    for b in batches:
        if b["t"]>0:per[b["ch"],(b["t"]-1)//128].append(b)
    for (ch,s,k),group in sorted(paths.items()):
        row=dict(job=j,ch=ch,stage=s,kind=KINDS[k],n=len(group),moves=sum(v["moves"] for v in group),
                 same=sum(v["equal_moves"] for v in group),epoch_changed=sum(v["epoch"]!=v["run_epoch"] for v in group))
        for a,b in (("origin","receive"),("receive","add"),("add","pick"),("pick","send"),("send","run"),
                    ("run","reply"),("reply","ack"),("ack","done")):
            ds=[v[b]-v[a] for v in group]
            row[a+"_"+b+"_ns"]=sum(ds)
            row[a+"_"+b+"_max"]=max(ds)
        tables["paths"].append(row)
    for ch in sorted(set(k[0] for k in times)):
        pending=times[ch,-1]["end"]
        for s in range((close-1)//128+1):
            frames=[times[ch,t] for t in range(1+s*128,min(close+1,129+s*128))]
            group=per[ch,s]
            total=sum(frames,Counter())
            row=dict(job=j,ch=ch,stage=s,**{k:total[k] for k in
                     ("add","moved","poll","empty","pick","full","accessible","ticking","all")},
                     best=min((b["rank"] for b in group),default=-1),worst=max((b["rank"] for b in group),default=-1),
                     peak=max([pending]+[f["peak"] for f in frames]))
            for f in frames:pending=f.get("end",pending)
            row.update(end=pending)
            for name,ds in dict(schedule=[b["poll"]-b["schedule"] for b in group],
                    target=[b["first_run"]-b["pick"] for b in group],
                    last=[b["last_reply"]-b["first_run"] for b in group],
                    feedback=[b["all"]-max(b["ack"],b["listen"]) for b in group],
                    batch=[b["all"]-b["pick"] for b in group]).items():
                row[name+"_ns"]=sum(ds)
                row[name+"_max"]=max(ds,default=0)
            tables["dispatch"].append(row)
    return mapped


def one(tables,path,j,*,review=None):
    targets=prior.prior.prev.validate(read(path/(j+"-pace233.csv.gz")),pace.ISLANDS[j[-2]])
    result=r.one(path,j,second_positions=targets)
    stats=read(path/(j+"-retry234.csv.gz"))
    check(len(stats)==CLOSE-1,"tail")
    validate(stats[:896],result[-1])
    work=defaultdict(list)
    with gzip.open(path/(j+"-life236.csv.gz"),"rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","header")
        events=prior.consume(tables,j,f,work,close=CLOSE)
        replay(tables,j,observe(tables,j,events),stats,expected_sites=28,close=CLOSE)
    check(any(v["job"]==j and v["header"] for v in tables["channels"]),"no writes")
    r.summarize(tables,j,result,default_space=False)
    prior.match(tables,j,work,close=CLOSE)
    jobs,times,batches=raw(path,j)
    mapped=summarize(tables,j,jobs,times,batches,work)
    gaps(tables,j,jobs,mapped,batches)
    if review is not None:review(tables,j,jobs,batches)
    return result


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-"+s+".csv.gz" for j in d.JOBS for s in
               ("pace233","retry234","life236","dispatch")],d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    write(tables,out)


if __name__=="__main__":cli(report)
