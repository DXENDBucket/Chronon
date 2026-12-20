"""Show observationally equal service gaps and reconstruct the outstanding lease sets at #243."""
import csv
import gzip
from collections import Counter, defaultdict
from itertools import combinations
import full243_report as prior
from full243_report import check, read, write, cli

MODES=("previous","priority","rotation","mailbox","channel","asleep","reloop","quota")


class Queue:
    """One target. A bucket's linked keys select one whole chunk at a time."""
    def __init__(self):
        self.levels=defaultdict(dict)
        self.replies=set()

    def add(self,rank,key,item):
        self.levels[rank].setdefault(key,[]).append(item)

    def move(self,key,old,new):
        group=self.levels[old].pop(key,None)
        if group:
            self.levels[new].setdefault(key,[]).extend(group)

    def choose(self,capacity=True):
        check(not self.replies,"unfinished batch")
        ranks=[r for r,v in self.levels.items() if v]
        if not ranks or not capacity:return ()
        bucket=self.levels[min(ranks)]
        items=bucket.pop(next(iter(bucket)))
        self.replies.update(items)
        return tuple(items)

    def ack(self,item):
        self.replies.remove(item)


def witness(mode,n):
    """F is posted. P is a two-member previous batch. Q is a higher/equal priority arrival."""
    check(mode in MODES and n>0,"scenario")
    q=Queue()
    for i in ("P1","P2"):q.add(1,"p",i)
    check(q.choose()==("P1","P2"),"start")
    q.ack("P1")
    if mode!="previous":q.ack("P2")
    other=Queue()
    inbox=[]
    if mode=="channel":other.add(1,"f","F")
    elif mode=="mailbox":inbox.append("F")
    else:q.add(1,"f","F")
    for step in range(1,n+1):
        rotation=mode=="rotation"
        if mode=="priority" or rotation:
            q.add(int(rotation),"q","Q"+str(step))
        if rotation:
            q.move("f",1,2)
            q.move("f",2,1)
        # Repeated ticks are observations, not synthetic calls to the game queue.
        poll=not q.replies and mode not in ("asleep","reloop") and (
            mode not in ("quota","mailbox","channel") or step==1)
        chosen=q.choose(mode!="quota") if poll else ()
        for item in chosen:q.ack(item)
        resident=int("f" in q.levels[1])
        wrong=int("f" in other.levels[1])
        check(resident+wrong+len(inbox)+int("F" in chosen)==1,"task location")
        yield dict(mode=mode,step=step,inbox=len(inbox),wrong=wrong,
                   resident=resident,unacked=len(q.replies),poll_queued=int(mode=="reloop"),
                   pop=int(poll),capped=int(mode=="quota"),moves=2*int(rotation),
                   same_level=int(rotation),other=len(chosen),selected="|".join(chosen),
                   posted_full=0,wrapped_full=int("F" in chosen),remaining_full=int("F" not in chosen))
    if inbox:q.add(1,"f",inbox.pop())
    if wrong:q.add(1,"f",other.levels[1].pop("f")[0])
    if q.replies:q.ack("P2")
    check(q.choose()==("F",),"release")
    q.ack("F")


def scan(lines,failed):
    """Snapshot exact live claim IDs at each first failure, never assign identity at a later poll."""
    active=defaultdict(set)
    current={}
    for line in lines:
        if any(k in line for k in (",fail,",",polls,",",acq,",",rel,")):
            t,_,kind,i,g,_,_,a,b,c=line.split(",")
            t,i,g,a,b,c=map(int,(t,i,g,a,b,c))
            if kind=="acq":active[i].add(a)
            elif kind=="rel":active[i].remove(a)
            elif kind=="fail":
                if 641<=t<=768:
                    check(len(active[i])==a>0 and not b,"first failure set")
                    current[t,i]=(g,tuple(sorted(active[i])))
            elif 641<=t<=768:
                epoch,ids=current.pop((t,i))
                failed[t,i]=epoch,ids,a
        yield line
    check(not current and not any(active.values()),"active edges")


def cuts(groups,tasks):
    """Static edge deletions at one observed cut; no simulated performance claim."""
    ids=sorted(tasks)
    for size in range(len(ids)+1):
        for choice in combinations(ids,size):
            chosen=set(choice)
            zero=[i for i,refs in groups.items() if refs<=chosen]
            yield dict(size=size,tasks="|".join(map(str,choice)),
                       edges=sum(len(v&chosen) for v in groups.values()),
                       zero=len(zero),blocked=len(groups)-len(zero))


def replay(tables,path,j):
    raw=defaultdict(list)
    jobs=defaultdict(list)
    failed={}
    stats=read(path/"runs"/(j+"-retry234.csv.gz"))
    check(len(stats)==1152,"history")
    with gzip.open(path/"runs"/(j+"-life236.csv.gz"),"rt",encoding="ascii") as stream:
        check(next(stream).strip()=="step,ns,event,id,epoch,x,z,a,b,c","raw")
        lines=prior.consume(raw,j,stream,jobs)
        prior.replay(raw,j,scan(prior.observe(raw,j,lines),failed),stats,expected_sites=28)
    prior.match(raw,j,jobs)
    for name in ("service","crossing","leases","claims"):
        with (path/(name+".csv")).open(encoding="utf8",newline="") as f:
            rows=[q for q in csv.DictReader(f) if q["job"]==j]
        check(rows==[{k:str(v) for k,v in q.items()} for q in raw[name]],name)
    work=[v for group in jobs.values() for v in group]
    held={q["task"]:q for q in raw["crossing"] if q["returned"]<=640 and q["resumed"]>768}
    check(all(q["unique"] and 0<=q["cancel"]<=640 for q in held.values()),"unmatched task")
    gap=[v for v in work if v["posted"]<=640 and v["wrapped"]>768]
    check(len(gap)==len({v["work"] for v in gap}) and
          {v["work"] for v in gap}>={q["work"] for q in held.values()},"work identity")
    for v in raw["service"]:
        if 640<=v["step"]<=768:
            check(v["before"]==len(gap) and not v["after"],"pending")
            if v["step"]>640:check(not (v["posted"] or v["wrapped"] or v["finished"]),"gap")
    groups={}
    sums=Counter()
    transient=0
    for (t,i),(g,ids,n) in sorted(failed.items()):
        sums[t]+=n
        long_ids=set(ids)&held.keys()
        check(long_ids and groups.setdefault(i,long_ids)==long_ids,"different long set")
        transient+=len(ids)-len(long_ids)
        check(t==641 or len(ids)==len(long_ids),"late short lease")
    check(all(sums[t]==stats[t-1]["generation"]+stats[t-1]["sync"] for t in range(641,769)),"count")
    check(len(failed)==len(groups)*128 and set.union(*groups.values())==set(held),"incomplete")
    check(raw["leases"][5]["failed"]==sum(sums.values()),"attempts")
    claims={(q["id"],q["task"]):q for q in raw["claims"]}
    for i,ids in groups.items():
        for task in sorted(ids):
            q=held[task]
            v=claims[i,task]
            check(v["acquisition"]<=640 and v["release"]==q["resumed"] and
                  all(failed[t,i][0]==v["epoch"] for t in range(641,769)),"claim life")
            tables["edges"].append(dict(job=j,holder=i,epoch=v["epoch"],task=task,source=q["source"],
                work=q["work"],cancel=q["cancel"],returned=q["returned"],wrapped=q["wrapped"],
                released=v["release"],last=int(v["release"]==max(held[a]["resumed"] for a in ids))))
    for cut in cuts(groups,held):
        tables["cuts"].append(dict(job=j,**cut))
    # Largest interval without any tagged FULL dispatch around the prescribed window.
    previous=max(v["wrapped"] for v in work if v["wrapped"]<=640)
    first=min(v["wrapped"] for v in work if v["wrapped"]>768)
    for v in sorted(gap,key=lambda v:v["work"]):
        tables["backlog"].append(dict(job=j,work=v["work"],source=v["source"],x=v["x"],z=v["z"],
            posted=v["posted"],wrapped=v["wrapped"],called=v["called"],finished=v["finished"],
            task=next((q["task"] for q in held.values() if q["work"]==v["work"]),""),
            earlier_posts=sum(u["work"]<v["work"] for u in gap),
            passed=sum(u["work"]>v["work"] and u["wrapped"]<v["wrapped"] for u in gap),
            ahead=sum(u["wrapped"]<v["wrapped"] for u in gap)))
    tables["window"].append(dict(job=j,pre=previous,post=first,empty=first-previous-1,
        outstanding=len(gap),holders=len(groups),failed=sum(sums.values()),consumers=len(held),
        transient641=transient,edges=sum(map(len,groups.values())),earliest=min(v["posted"] for v in gap),
        last_wrapped=max(v["wrapped"] for v in gap),last_return=max(v["finished"] for v in gap),
        shutdown=sum(v["wrapped"]==1153 for v in gap)))


def report(root,out):
    tables=defaultdict(list)
    for mode in MODES:
        trace=list(witness(mode,128))
        check(all((q["posted_full"],q["wrapped_full"],q["remaining_full"])==(0,0,1) for q in trace),"projection")
        tables["events"].extend(trace)
        tables["model"].append(dict(mode=mode,**{k:sum(v[k] for v in trace) for k in
            ("inbox","wrong","resident","unacked","poll_queued","pop","capped","moves","same_level",
             "other","posted_full","wrapped_full","remaining_full")}))
    for j in prior.d.JOBS:replay(tables,root.parent/"243",j)
    write(tables,out)


if __name__=="__main__":cli(report)
