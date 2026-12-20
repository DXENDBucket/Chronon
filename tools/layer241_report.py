"""Bound future wait and actual scheduling latency without changing completion order."""
from collections import defaultdict
import gzip
import layer241_runs as d
from life236_report import replay,prev,r,check,read,write,cli,validate


def observe(tables,j,lines):
    ready={}
    tracks={}
    cancelled={}
    current={}
    last=-1
    for line in lines:
        previous=last
        last=int(line.split(",",2)[1])
        check(last>=previous,"clock")
        if not any(s in line for s in (",dependency,",",state,",",continuation,",",submit,",",sample,")):
            yield line
            continue
        step,ns,e,i,_,x,z,a,b,c=line.strip().split(",")
        t,n,i,x,z,a,b,c=map(int,(step,ns,i,x,z,a,b,c))
        if e=="state":
            if b==1 and a in current:
                q=current.pop(a)
                check(q["observed"]>0 and q["submit"]>0 and q["callback"]>0,"missing continuation")
                cancel=cancelled.get(a,(-1,-1))
                elapsed=n-q["start"]
                check(q["start"]<=q["observed"]<=q["callback"]<=q["submit"]<=n and
                      q["start"]<=q["pending"]<=q["observed"],"wait bounds")
                row=dict(job=j,task=a,seq=q["seq"],source=q["source"],x=q["x"],z=q["z"],level=q["level"],
                    returned=q["step"],cancel=cancel[0],resumed=t,start_ns=q["start"],span_ns=elapsed,
                    future_min_ns=q["pending"]-q["start"],future_max_ns=q["observed"]-q["start"],
                    until_continuation_ns=q["callback"]-q["start"],
                    submit_to_run_ns=n-q["submit"],samples=q["samples"])
                tables["dependencies"].append(row)
            if b==2:cancelled[a]=(t,n)
            if b==3 and c>=0:ready[a]=(t,n,c)
            yield line
        elif e=="dependency":
            ts,at,code=ready.pop(a)
            check(ts==t and a not in current and code in (0,1),"dependency identity")
            current[a]=dict(step=t,start=at,source=i,x=x,z=z,level=c,seq=b,
                samples=0,observed=at if code==1 else 0,pending=at,callback=0,submit=0)
        elif e=="submit" and b==0:
            continue
        else:
            q=current[a]
            check(b==q["seq"],"different wait")
            if e=="sample":
                q["samples"]+=1
                if c==0:
                    check(not q["observed"],"completion reverted")
                    # status() was read before row() timestamped the line. Under the
                    # same monitor the preceding row is a conservative floor.
                    q["pending"]=max(q["pending"],previous)
                else:
                    check(c==1,"abnormal")
                    if not q["observed"]:q["observed"]=n
            elif e=="continuation":
                check(c==1 and not q["callback"],"not completed normally")
                q["callback"]=n
                if not q["observed"]:q["observed"]=n
            elif e=="submit":
                check(c==1 and q["callback"] and not q["submit"],"early submit")
                q["submit"]=n
            else:raise ValueError(e)
    check(not current and not ready,"unreleased waits")


def one(tables,path,j):
    targets=prev.validate(read(path/(j+"-pace233.csv.gz")),d.prev.prev.prev.ISLANDS[j[1]])
    result=r.one(path,j,second_positions=targets)
    stats=read(path/(j+"-retry234.csv.gz"))
    check(len(stats)==1152,"tail")
    validate(stats[:896],result[-1])
    with gzip.open(path/(j+"-life236.csv.gz"),"rt",encoding="ascii") as f:
        check(next(f).strip()=="step,ns,event,id,epoch,x,z,a,b,c","header")
        replay(tables,j,observe(tables,j,f),stats,expected_sites=22)
    r.summarize(tables,j,result,default_space=False)
    tasks={v["task"] for v in tables["claims"] if v["job"]==j and v["first"]<=768<v["release"]}
    for q in tables["dependencies"]:
        if q["job"]==j and (q["span_ns"]>1_000_000_000 or q["task"] in tasks and q["returned"]<=768<=q["resumed"]):
            tables["long"].append(dict(q,across_input=int(q["task"] in tasks)))


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-"+s+".csv.gz" for j in d.JOBS for s in
               ("pace233","retry234","life236")],d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    write(tables,out)


if __name__=="__main__":
    cli(report)
