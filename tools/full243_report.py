"""Follow original FULL work identities, and join by source holder and actual time range."""
from collections import Counter,defaultdict
import gzip
import math
import full243_runs as d
import layer241_report as prior
from layer241_report import replay,r,check,read,write,cli,validate,observe


def consume(tables,j,lines,work,*,close=1153):
    pending={}
    clock=0
    writes=defaultdict(Counter)
    for line in lines:
        if ",begin," in line:writes.clear()
        if ",channel," in line:
            t,_,_,_,_,_,_,kind,amount,sites=line.strip().split(",")
            k=int(kind)
            check(int(amount)>=0 and sites=="5" and 1<=k<=4,"write sites")
            group=writes[(int(t)-1)//128]
            key=("region","external","header","padding")[k-1]
            group[key]+=int(amount)
            group[key+"_calls"]+=1
            continue
        if ",full," not in line:
            yield line
            continue
        t,ns,_,node,epoch,x,z,key,phase,main=line.strip().split(",")
        t,ns,node,x,z,key,phase,main=map(int,(t,ns,node,x,z,key,phase,main))
        check(ns>=clock and main in (0,1) and node>0 and key>0,"producer")
        clock=ns
        if phase==0:
            check(key not in pending,"identity")
            pending[key]=[]
        events=pending[key]
        check(len(events)==phase and (not events or events[0][2]==node),"producer order")
        events.append((ns,t,node,main))
        if phase!=5:continue
        pending.pop(key)
        stamps=[e[0] for e in events]
        item=dict(job=j,work=key,source=node,x=x,z=z,posted=events[0][1],wrapped=events[1][1],
                  called=events[2][1],finished=t,main=events[3][3],start_ns=stamps[0],
                  span_ns=ns-stamps[0],sort_ns=stamps[1]-stamps[0],executor_ns=stamps[2]-stamps[1],
                  conversion_ns=stamps[4]-stamps[3],completion_ns=stamps[5]-stamps[4],
                  bridge_ns=stamps[3]-stamps[2])
        check(sum(item[k+"_ns"] for k in ("sort","executor","conversion","completion","bridge"))==
              item["span_ns"],"sum")
        work[node].append(item)
    check(not pending,"unfinished FULL")
    if writes:
        for index in range((close-1)//128+1):
            stats=writes[index]
            tables["channels"].append(dict(job=j,stage=index,
                **{name+suffix:stats[name+suffix] for name in ("region","external","header","padding")
                   for suffix in ("","_calls")}))


def service(tables,j,jobs,*,close=1153):
    steps=defaultdict(lambda:defaultdict(list))
    for v in jobs:
        for name in ("posted","wrapped","finished"):
            t=v[name]
            check(-1<=t<=close,"step")
            steps[t][name].append(v)
    early={}
    late={}
    for t in range(-1,close+1):
        s=steps[t]
        for v in s["posted"]:early[v["work"]]=t
        for v in s["wrapped"]:
            early.pop(v["work"])
            late[v["work"]]=t
        for v in s["finished"]:late.pop(v["work"])
        tables["service"].append(dict(job=j,step=t,posted=len(s["posted"]),wrapped=len(s["wrapped"]),
            finished=len(s["finished"]),before=len(early),after=len(late),
            oldest_before=t-min(early.values(),default=t),oldest_after=t-min(late.values(),default=t)))
    check(not early and not late,"unserved")


def intervals(jobs):
    # Only original FULL jobs are visible. The sorter also dispatches other work.
    spans=[]
    for a,b in sorted((v["start_ns"]+v["sort_ns"],v["start_ns"]+v["span_ns"]) for v in jobs):
        if spans and spans[-1][1]>=a:spans[-1][1]=max(b,spans[-1][1])
        else:spans.append([a,b])
    return spans


def match(tables,j,work,*,close=1153):
    jobs=[item for group in work.values() for item in group]
    service(tables,j,jobs,close=close)
    spans=intervals(jobs)
    for phase in ("sort","executor","conversion","completion","bridge","span"):
        values=sorted(item[phase+"_ns"] for item in jobs if 1<=item["posted"]<=768)
        n=len(values)
        check(n>0,"no tasks")
        tables["producer"].append(dict(job=j,stage=phase,n=n,mean_ns=sum(values)/n,
            **{"p"+str(p)+"_ns":values[math.ceil(n*p/100)-1] for p in (50,95,99)},
            max_ns=values[-1],above1s=sum(v>10**9 for v in values)))
    for q in tables["dependencies"]:
        if q["job"]!=j or q["span_ns"]<10**9:continue
        # Multiple waiting tasks can share a producer. Never classify by coordinates alone.
        a=q["start_ns"]
        b=a+q["until_continuation_ns"]
        candidates=[v for v in work[q["source"]] if v["start_ns"]<=b and v["start_ns"]+v["span_ns"]>=a]
        unique=len(candidates)==1 and q["level"]==11
        row=dict(q,matches=len(candidates),unique=int(unique))
        for name in ("work","posted","wrapped","called","finished","main","sort_ns","executor_ns",
                     "conversion_ns","bridge_ns","completion_ns"):
            row[name]=candidates[0][name] if unique else ""
        if unique:
            v=candidates[0]
            check((v["x"],v["z"])==(q["x"],q["z"]),"different holder")
        row["sorting_overlap_ns"]=row["other_full_ns"]=""
        if unique:
            left=max(a,v["start_ns"])
            right=min(b,v["start_ns"]+v["sort_ns"])
            row["sorting_overlap_ns"]=max(0,right-left)
            row["other_full_ns"]=sum(max(0,min(end,right)-max(start,left)) for start,end in spans)
            check(row["other_full_ns"]<=row["sorting_overlap_ns"],"union")
        tables["crossing"].append(row)
    for item in jobs:
        if item["span_ns"]>=10**9:tables["expensive"].append(item)


def one(tables,path,j):
    targets=prior.prev.validate(read(path/(j+"-pace233.csv.gz")),8)
    result=r.one(path,j,second_positions=targets)
    stats=read(path/(j+"-retry234.csv.gz"))
    check(len(stats)==1152,"tail")
    validate(stats[:896],result[-1])
    work=defaultdict(list)
    with gzip.open(path/(j+"-life236.csv.gz"),"rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","header")
        replay(tables,j,observe(tables,j,consume(tables,j,f,work)),stats,expected_sites=28)
    check(any(v["job"]==j and v["header"] for v in tables["channels"]),"no region files")
    r.summarize(tables,j,result,default_space=False)
    match(tables,j,work)


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-"+s+".csv.gz" for j in d.JOBS for s in
               ("pace233","retry234","life236")],d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    write(tables,out)


if __name__=="__main__":cli(report)
