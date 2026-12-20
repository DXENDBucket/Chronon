"""Separate pre-selection from subsequent service across the recorded #249 interval boundary."""
from collections import defaultdict
import gzip

import budget249_report as b
from budget249_report import check,read,write,cli


def stamps(path,j):
    ticks={}
    counts=defaultdict(int)
    with gzip.open(path/(j+"-dispatch.csv.gz"),"rt",encoding="ascii") as f:
        next(f)
        for line in f:
            t,_,ch,event,i,_=line.split(",",5)
            if event=="poll":
                counts[ch]+=1
                ticks["poll",int(ch),counts[ch]]=int(t)
            if event in ("send","listen","pick","schedule"):
                ticks[event,int(ch),counts[ch]+int(event=="schedule")]=int(t)
    return ticks


def classify(t,poll,pick,last_send,listen,run):
    check(t<=poll<=pick<=last_send<=listen and pick<=run,"bad clock")
    if run==t:return "same"
    if poll>t:return "pre_poll"
    if pick>t:return "pre_pick"
    if listen==t:return "published"
    return "straddled"


def edges(path,j,jobs,groups):
    ticks=stamps(path,j)
    first={}
    for v in jobs.values():
        k=v["ch"],v["batch"]
        if k not in first or (v["run"],v["ask"])<(first[k]["run"],first[k]["ask"]):first[k]=v
    groups={(v["ch"],v["batch"]):v for v in groups}
    for k,v in groups.items():v["first_step"]=first[k]["called"]
    for v in b.stages(read(path/(j+"-turn.csv.gz"))):
        t,ch=v["step"],v["ch"]
        info=b.transfer(v,jobs,groups)
        if not info["next_nonempty"]:continue
        prev=jobs[v["prior"]]
        k=ch,prev["batch"]+1
        x=first[k]
        nxt=groups[k]
        issued,poll,pick,send,listen=[ticks[key,ch,nxt["ordinal"]] for key in
                                     ("schedule","poll","pick","send","listen")]
        check(issued==t and pick==x["chosen"] and nxt["schedule"]>=prev["ack"],"continuation")
        phase=classify(t,poll,pick,send,listen,x["called"])
        yield dict(job=j,stage=(t-1)//128,step=t,prior=v["prior"],first=x["id"],arm=b.ARMS[v["arm"]-1],
                   ok=v["ok"],direct=info["direct"],phase=phase,poll=poll,pick=pick,last_send=send,
                   listen=listen,run=x["called"],batch_size=nxt["size"],pre_ns=nxt["poll"]-nxt["schedule"],
                   issue_ns=x["send"]-nxt["poll"],post_ns=x["run"]-x["send"],
                   lower_ns=max(0,x["run"]-nxt["listen"]),gate_ns=v["left"]-v["exit"])


def summary(tables,items):
    grouped=defaultdict(list)
    for row in items:
        grouped[row["job"],row["stage"],row["arm"],row["phase"]].append(row)
    for (j,s,a,p),rows in sorted(grouped.items()):
        entry=dict(job=j,stage=s,arm=a,phase=p,n=len(rows),ok=sum(x["ok"] for x in rows),
                   direct=sum(x["direct"] for x in rows))
        for k in ("pre_ns","issue_ns","post_ns","lower_ns"):
            values=sorted(x[k] for x in rows)
            entry[k]=sum(values)
            entry["p50_"+k]=values[(len(values)-1)//2]
        tables["segments"].append(entry)


def report(root,out):
    tables=defaultdict(list)
    next_by_phase={}
    for j in b.d.JOBS:
        path=root/"runs"
        jobs,_,groups=b.h.prior.raw(path,j)
        rows=list(edges(path,j,jobs,groups))
        summary(tables,rows)
        paid=[v for v in rows if v["step"]<=768 and v["arm"] in ("joined","miss")]
        check(len(paid)==(878 if j=="0BRM" else 5688),"scope")
        for v in paid:
            if j=="0BRM" and v["step"]==641 or v==next_by_phase.setdefault((j,v["phase"]),v):
                tables["cases"].append(v)
    write(tables,out)


if __name__=="__main__":cli(report)
