"""Join the exact blocking tasks, regions, per-cell storage admissions and executing turns."""
from collections import defaultdict
from unittest.mock import patch
import lane269_report as lane
import span300_report as span
import turn301_runs as d
from span300_report import prev,check,v,cli,read


def phases(slot,left,right):
    req,entered,end,back,issued,start=(slot[k] for k in ("request","enter","exit","returned","issued","start"))
    check(issued>0 and issued<=start<=entered and req<=entered<=end<=back,"turn timeline")
    # The mailbox runner may have been submitted before our foreground request.
    points=[req,max(req,issued),max(req,start),entered,end,back]
    return [lane.amount((left,right),(a,b)) for a,b in zip(points,points[1:])]


def audit(tables,j,path):
    events=v.parse(path/f"{j}-visit.csv.gz")
    work=defaultdict(list)
    span.spans(tables,j,path)
    for a in tables["span"]:
        if a["job"]==j and a["cycle"]==1:
            work["visit"].append(dict(job=j,cycle=1,x=a["x"],step=a["tick"]-1,start=a["start"],
                got=a["got"],get_ns=a["sync"],park_ns=a["parked"]))
    # Use the two-lap command timeline above in place of the single-use scouting fixture.
    with patch.object(lane.b.s,"audit",lambda *args:None):
        lane.b.audit(work,j,path,None)
    lane.trace(tables,j,path,events,work)
    for name in ("cause","regions","turns","waiters"):
        tables[name].extend(dict(r,job=j) for r in work[name])
    slots=defaultdict(list)
    for s in read(path/f"{j}-slots.csv.gz"):slots[s["region"]].append(s)
    threads={r["id"]:r["thread"] for r in read_regions(path,j)}
    for wait in tables["delays"]:
        if wait["job"]!=j:continue
        region=wait["region"]
        columns=slots[region]
        spans=[(s,phases(s,wait["start"],wait["end"])) for s in columns]
        live=[(s,p) for s,p in spans if sum(p)]
        fields=("permit","schedule","inside","storage","wake")
        sums={k:sum(p[i] for s,p in live) for i,k in enumerate(fields)}
        check(sum(sums.values())==wait["queue"]+wait["service"]+wait["wake"] and
              sums["storage"]==wait["service"] and sums["wake"]==wait["wake"],"overlap")
        own=[(s,p) for s,p in live if s["source"]==threads[region] and s["issued"]>=s["request"]]
        tables["handoff"].append(dict(job=j,site=wait["site"],kind=wait["kind"],region=region,
            n=len(live),from_builder=len(own),dispatch_own=sum(p[1] for s,p in own),
            dispatch_long=max((p[1] for s,p in live),default=0),
            long_slots=sum(p[1]>=1000000 for s,p in live),slow=sum(p[1] for s,p in live if p[1]>=1000000),
            changes=sum(a["io"]!=b["io"] for a,b in zip(columns,columns[1:])),
            cycles=sum(s["cycles"] for s,p in live),**sums))


def read_regions(path,j):
    return [{k:int(x) for k,x in v.items() if k!="bits"} for v in
            lane.prev.p.records(path/f"{j}-regions.csv.gz")]


def inspect(tables,j,path):
    prev.inspect(tables,j,path)
    audit(tables,j,path)


def partial(path,j):
    t=defaultdict(list)
    prev.window.visits(t,j,path)
    prev.actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["bricks"],{k:sum(a[k] for a in t["handoff"]) for k in
         ("n","from_builder","permit","schedule","dispatch_own","inside","storage","wake")})


def report(root,out):
    prev.old.compare(root,out,d,{},[k+".csv.gz" for k in d.LOG],inspect)


if __name__=="__main__":cli(report)
