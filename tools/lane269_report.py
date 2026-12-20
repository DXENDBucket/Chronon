"""Resolve the work holding each worldgen batch, independent of the target's own task ID."""
from collections import defaultdict
import csv

import bitmap261_report as old
import lane269_runs as d
from bitmap261_report import b,check,prev,cli


def amount(*windows):
    return max(0,min(v[1] for v in windows)-max(v[0] for v in windows))


def validate(rows):
    turns={}
    batches=defaultdict(list)
    for t in rows:
        clock=[t[k] for k in "origin added poll ask run enter reply all".split()]
        check(0<clock[0] and clock==sorted(clock),"incomplete or inverted turn")
        check(t["id"] not in turns,"duplicate submission")
        turns[t["id"]]=t
        batches[t["port"],t["batch"]].append(t)
    last={}
    for (p,seq),group in sorted(batches.items()):
        t=group[0]
        check(all((v["size"],v["poll"],v["all"])==(len(group),t["poll"],t["all"])
                  for v in group),"incomplete batch")
        check(t["poll"]>=last.get(p,0),"batch advanced early")
        last[p]=t["all"]
    check(turns,"no generation turns")
    return turns,batches


def prior(target,actor,window,join):
    if target["port"]!=actor["port"] or actor["batch"]>=target["batch"]:return 0
    return amount(window,join,(target["added"],target["poll"]),(actor["enter"],actor["reply"]))


def breakdown(left,right,region,slots):
    window=left,right
    def part(a,b):return sum(amount(window,(s[a],s[b])) for s in slots)
    queue=part("request","enter")
    service=part("enter","exit")
    wake=part("exit","returned")
    build=amount(window,(region["begin"],region["end"]))
    check(0<=queue+service+wake<=build<=right-left,"invalid producer partition")
    return dict(queue=queue,service=service,wake=wake,
                other_build=build-queue-service-wake,outside_build=right-left-build)


def trace(tables,j,path,events,local):
    calls,_,regions=old.region_stats(local,j,path)
    slots=defaultdict(list)
    for s in prev.read(path/f"{j}-slots.csv.gz"):slots[s["region"]].append(s)
    turns,batches=validate(prev.read(path/f"{j}-lane.csv.gz"))
    issued={}
    for q in calls.values():
        if not 125<=q["tick"]<=240:continue
        t=turns.get(q["turn"])
        check(t and t["thread"]==q["thread"] and t["enter"]<=q["begin"]<=q["end"]<=t["reply"],
              "query outside generation turn")
        issued[q["id"]]=t
    waits=[]
    for v in local["waiters"]:
        if v["tick"]==0:continue
        actor=issued[v["id"]]
        check(v["begin"]<=v["end"] and actor["enter"]<=v["begin"] and v["end"]<=actor["reply"],"wait span")
        waits.append((v,actor))
        tables["owner"].append(dict(job=j,**v,turn=actor["id"],cx=actor["x"],cz=actor["z"],
            target=actor["status"],port=actor["port"],batch=actor["batch"],size=actor["size"]))
    check(len(waits)>0,"no live waits")
    tables["scope"].append(dict(job=j,turns=len(turns),batches=len(batches),calls=len(issued),
        waits=len(waits),missing_from_centre=sum(v["task"]==0 for v,t in waits)))
    def split(site,kind,v,left,right):
        if right<=left:return
        reg=regions[v["region"]]
        table=slots[v["region"]]
        parts=breakdown(left,right,reg,table)
        tables["delays"].append(dict(job=j,site=site,kind=kind,call=v["id"],region=v["region"],
             rx=reg["rx"],rz=reg["rz"],start=left,end=right,elapsed=right-left,**parts))
    for c in local["cause"]:
        site=c["site"]
        order=next(e["ns"] for e in events if e["event"]=="order" and e["x"]==site)
        visit=next(v for v in local["visit"] if v["x"]==site and v["cycle"]==1)
        window=order+visit["start"],order+visit["got"]
        check(window[1]-window[0]==c["get_ns"],"different request")
        pieces=[u for u in local["turns"] if u["task"]==c["task"] and u["site"]==site and
                u["state"]=="enqueue" and u["overlap"]]
        direct=held=single=before=coincident=0
        for v,actor in waits:
            if v["task"]==c["task"]:
                check((actor["x"],actor["z"],actor["status"])==(site,0,11),"wrong owner")
                direct+=amount(window,(v["begin"],v["end"]))
                split(site,"direct",v,max(window[0],v["begin"]),min(window[1],v["end"]))
        for u in pieces:
            lo,hi=u["start_ns"],u["end_ns"]
            targets=[t for t in turns.values() if (t["x"],t["z"],t["status"])==(site,0,11)
                     and lo<=t["origin"]<=t["enter"]<=hi]
            check(len(targets)==1,"ambiguous centre submission")
            t=targets[0]
            before+=amount(window,(lo,t["added"]))
            for v,a in waits:
                left=max(window[0],lo)
                right=min(window[1],hi)
                interval=v["begin"],v["end"]
                overlap=amount((left,right),interval)
                if not overlap:continue
                coincident+=overlap
                covered=prior(t,a,(left,right),interval)
                held+=covered
                if covered:
                    split(site,"prior",v,max(left,t["added"],v["begin"]),min(right,t["poll"],v["end"]))
                if a["size"]==1:single+=covered
                tables["overlap"].append(dict(job=j,site=site,step=c["step"],task=c["task"],turn=t["id"],
                    port=t["port"],batch=t["batch"],added=t["added"],poll=t["poll"],run=t["enter"],
                    actor=a["id"],other_port=a["port"],other_batch=a["batch"],size=a["size"],
                    cx=a["x"],cz=a["z"],other_all=a["all"],call=v["id"],x=v["x"],z=v["z"],
                    rx=v["rx"],rz=v["rz"],start=v["begin"],end=v["end"],overlap=overlap,prior=covered))
        check(sum(u["overlap"] for u in pieces)==c["enqueue"] and
              held+before<=c["enqueue"] and direct<=c["run"] and coincident<=c["enqueue"],"double count")
        covered_intervals=sorted((r["start"],r["end"]) for r in tables["delays"]
                                 if r["job"]==j and r["site"]==site)
        check(all(a[1]<=b[0] for a,b in zip(covered_intervals,covered_intervals[1:])) and
              sum(h-l for l,h in covered_intervals)==direct+held,"duplicate coverage")
        tables["blocking"].append(dict(job=j,site=site,get_ns=c["get_ns"],direct=direct,
            dispatch=c["enqueue"],pre_add=before,coincident=coincident,prior=held,single=single,
            other=c["get_ns"]-direct-held))


def audit(tables,j,path,result):
    local=defaultdict(list)
    shared=("visit","summary","timing","after")
    for name in shared:local[name]=[v for v in tables[name] if v["job"]==j]
    b.audit(local,j,path,result)
    events=prev.parse(path/f"{j}-visit.csv.gz")
    trace(tables,j,path,events,local)
    for name,group in local.items():
        if name not in shared:
            tables[name].extend(dict(v,job=j) for v in group)


def original(tables):
    path=d.EXP.parent/"261"
    def rows(name):
        with (path/(name+".csv")).open() as f:return list(csv.DictReader(f))
    events=prev.parse(path/"runs/0BM-visit.csv.gz")
    for turn in rows("turns"):
        if turn["state"]!="enqueue" or not int(turn["overlap"]):continue
        x=int(turn["site"])
        base=next(v["ns"] for v in events if v["event"]=="order" and v["x"]==x)
        visit=next(v for v in rows("visit") if v["cycle"]=="1" and int(v["x"])==x)
        span=(base+int(visit["start"]),base+int(visit["got"]))
        queued=int(turn["start_ns"]),int(turn["end_ns"])
        for v in rows("waiters"):
            overlap=amount(span,queued,(int(v["begin"]),int(v["end"])))
            if overlap:tables["historical"].append(dict(site=x,task=turn["task"],dispatch=turn["overlap"],
                    other=v["task"],call=v["id"],x=v["x"],z=v["z"],region=v["region"],overlap=overlap))


def report(root,out):
    extra=[f"{j}-unvisited{i}.{suffix}" for j in d.JOBS for i in (8,9) for suffix in ("txt","bin")]
    extra.extend(f"{j}-{k}.csv.gz" for j in d.JOBS for k in (*d.prev.LOG,"lane"))
    prev.report(root,out,d,b.s.leases,extra,audit)
    tables=defaultdict(list)
    original(tables)
    prev.write(tables,out)


if __name__=="__main__":cli(report)
