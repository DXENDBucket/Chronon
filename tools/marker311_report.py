"""Check the client-side position of every marker independently from both feedback channels."""
from collections import defaultdict
from unittest.mock import patch
import progress310_report as previous
from progress310_report import (first,prev,core,v,window,check,actions,read,write,items,cli,evaluate)
import marker311_runs as d

FAMILIES={"ordinary":prev.old.PAIRS[:1],"slow":prev.old.PAIRS[4:]}


def resources(t,j,path,events):
    machine=read(path/f"{j}-machine.csv.gz")
    # First and last ticks of the movement load. Costs below use whole 250ms samples only.
    orders=items(events,"order")
    marks=items(v.parse(path/f"{j}-transit.csv.gz"),"wire")
    measurements=[r for r in t["transit"] if r["job"]==j]
    for a,b in zip(machine,machine[1:]):
        if a["epoch"]<orders[0]["epoch"] or b["epoch"]>orders[-1]["epoch"]:continue
        def delta(k):return b[k]-a[k]
        span=delta("total")
        check(span>0,"zero period")
        residual=span-delta("idle")-sum(delta(k) for k in ("server","home","away"))
        centres=[r for m,r in zip(marks,measurements,strict=True) if a["epoch"]<=m["epoch"]<b["epoch"]]
        t["system"].append(dict(job=j,epoch=a["epoch"],span=span,idle=delta("idle"),
             other=residual,server=delta("server"),home=delta("home"),away=delta("away"),
             n=len(centres),slow=sum(r["handoff"]>=40000000 for r in centres),
             maximum=max((r["handoff"] for r in centres),default=-1)))
    for label,start in (("movement",orders[0]["epoch"]),("last",next(e["epoch"] for e in orders if e["step"]>=641))):
        end=orders[-1]["epoch"]
        line=[r for r in machine if start<=r["epoch"]<=end]
        check(len(line)>15 and all(a["ns"]<b["ns"] and a["total"]<b["total"] and a["epoch"]<=b["epoch"]
                                   for a,b in zip(line,line[1:])),"missing samples")
        counts={k:line[-1][k]-line[0][k] for k in line[0] if k not in ("cost","epoch")}
        check(min(counts.values())>=0,"CPU counter reversal")
        other=counts["total"]-counts["idle"]-sum(counts[r] for r in ("server","away","home"))
        t["machine"].append(dict(job=j,phase=label,samples=len(line),other=other,**counts,
           longest=max(b["ns"]-a["ns"] for a,b in zip(line,line[1:])),cost=sum(a["cost"] for a in line)))


def marker(t,j,path,events):
    who,={e["b"] for e in events if e["event"]=="regular" and e["x"]>0}
    emitted=items(events,"markSent")
    responses=items(events,"markReply")
    costs=items(events,"markCost")
    client=items(v.parse(path/f"{j}-intent.csv.gz"),"marked")
    check(emitted and len(emitted)==len(responses)==len(costs)==len(client),"missing response")
    for a,b,c,f in zip(emitted,responses,costs,client,strict=True):
        check(a["x"]==b["x"]==c["x"]==f["value"]==f["serial"] and a["a"]==who and
              a["ns"]<b["ns"] and c["a"]>=0,"wrong connection or crossed prefix")
        t["markers"].append(dict(job=j,id=a["x"],step=a["step"],reply=b["step"],prefix=a["b"],
                                 ns=b["ns"]-a["ns"],cost=c["a"],visit=f["visit"]))
    source=iter(r for r in t["progress"] if r["job"]==j)
    pending=known=raw=count=0
    for e in events:
        k=e["event"]
        if k=="send" and e["x"]:count+=1
        if k=="receipt":raw=e["b"]
        if k=="markSent":
            check(not pending and e["x"]==count>max(raw,known) and e["b"]==raw,"duplicate probe")
            pending=count
        if k=="markReply":
            check(e["x"]==pending>known,"reply token")
            known,pending=pending,0
        if k=="combined" and e["x"]==who:
            check((e["a"],e["b"],e["c"])==(known,pending,count-max(raw,known)),"live progress")
            if 129<=e["step"]<=768:
                r=next(source)
                check(e["step"]==r["step"] and r["raw"]>=e["c"]>=r["low"],"overclaim")
                t["pairedSignal"].append(dict(**r,marker=e["c"],pending=pending))
    check(not pending and next(source,None) is None,"drain")
    samples=[r for r in t["pairedSignal"] if r["job"]==j]
    for stage,part in [("all",samples),("last",[s for s in samples if s["step"]>=641])]:
        t["quality"].append(evaluate(j,stage,part,"marker"))
        near=[r for r in part if r["high"]==0]
        for k in ("valid","raw","best","marker"):
            t["unknown"].append(dict(job=j,stage=stage,source=k,n=len(part),clear=len(near),
                stale=sum(r[k]>0 for r in near),over=sum(max(0,r[k]-r["high"]) for r in part),
                unresolved=sum(r["low"]>0 and r[k]==0 for r in part),known=sum(r[k]==0 for r in part)))


def inspect(t,j,path):
    previous.inspect(t,j,path)
    events=v.parse(path/f"{j}-visit.csv.gz")
    marker(t,j,path,events)
    resources(t,j,path,events)


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["bricks"][0],len(t["markers"]),t["unknown"][1],t["unknown"][3],flush=True)


def report(root,out):
    with patch.object(core,"actions",actions):
        prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz","intent.csv.gz","transit.csv.gz","machine.csv.gz"],inspect)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    with patch.object(first,"FAMILIES",FAMILIES):first.summary(out)


if __name__=="__main__":cli(report)
