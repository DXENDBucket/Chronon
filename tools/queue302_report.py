"""Partition pre-dispatch time strictly inside validated storage and generation spans."""
from collections import defaultdict,Counter
import queue302_runs as d
import turn301_report as prev
from turn301_report import lane,read,cli,check


def preceding(turns,s,left,right):
    key=(s["box"],s["seq"])
    actor=turns[key]
    check(all(actor[k]==s[k] for k in ("x","z","issued","start","source","io")) and actor["kind"]==1
          and actor["enter"]<=s["enter"]<=actor["exit"]<=s["exit"]<=actor["stop"],"wrong consumer")
    lo=max(left,s["request"])
    hi=min(right,s["issued"])
    if hi<=lo:return
    upper=hi
    for seq in range(s["seq"]-1,0,-1):
        r=turns[s["box"],seq]
        later=turns[s["box"],seq+1]["issued"]
        check(r["issued"]<=r["start"]<=later,"reversed queue")
        if r["kind"]:
            check(r["start"]<=r["enter"]<=r["exit"]<=later,"turn overlap")
        a=max(lo,r["issued"])
        if a<upper:
            held=lane.amount((a,upper),(r["enter"],r["exit"]))
            proven=lane.amount((a,upper),(r["enter"],r["exit"]),(s["queued"],upper))
            scheduled=lane.amount((a,upper),(r["issued"],r["start"]))
            yield dict(prior=seq,kind=r["kind"],px=r["x"],pz=r["z"],cycles=r["cycles"],
                       length=upper-a,front=held,after_submit=proven,ready=scheduled,rest=upper-a-held-scheduled)
            upper=a
        if upper<=lo:break
    check(upper==lo,"unmatched permit")


def inspect(tables,j,path):
    prev.inspect(tables,j,path)
    grants=read(path/f"{j}-turns302.csv.gz")
    turns={(r["box"],r["seq"]):r for r in grants}
    check(len(grants)==len(turns),"duplicate dispatch")
    slots=defaultdict(list)
    for s in read(path/f"{j}-slots.csv.gz"):slots[s["region"]].append(s)
    for wait in tables["delays"]:
        if wait["job"]!=j:continue
        area=wait["region"]
        kinds=defaultdict(Counter)
        for s in slots[area]:
            check(s["request"]<=s["queued"]<=s["returned"],"submit timeline")
            for r in preceding(turns,s,wait["start"],wait["end"]):
                count=kinds[r["kind"]]
                count["n"]+=1
                remote=(s["x"]//32,s["z"]//32)!=(r["px"]//32,r["pz"]//32)
                count["different"]+=int(remote)
                count["other_region"]+=r["after_submit"]*remote
                for k in ("length","front","after_submit","ready","rest"):count[k]+=r[k]
                if r["length"]>=1000000:
                    tables["long"].append(dict(job=j,site=wait["site"],area=area,x=s["x"],z=s["z"],
                        box=s["box"],seq=s["seq"],**r))
        for k,c in sorted(kinds.items()):
            tables["prior"].append(dict(job=j,site=wait["site"],area=area,kind=k,**c))
    check(sum(a["length"] for a in tables["prior"] if a["job"]==j)==
          sum(a["permit"] for a in tables["handoff"] if a["job"]==j),"missing coverage")


def report(root,out):
    prev.prev.old.compare(root,out,d,{},[k+".csv.gz" for k in d.LOG],inspect)


if __name__=="__main__":cli(report)
