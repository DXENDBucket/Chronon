"""Reconstruct actual first-arrival service, without claiming causality from stage overlaps."""
from collections import defaultdict
from pathlib import Path
import release297_report as prev
from release297_report import v,check,cli
from revision290_report import rows,read,write


def spans(tables,j,path):
    events=v.parse(path/f"{j}-visit.csv.gz")
    by=defaultdict(list)
    for e in events:by[e["event"]].append(e)
    data=prev.old.prev.prior.split(read(path/f"{j}-loop.csv.gz"), read(path/f"{j}-cover.csv.gz"))
    worst=max(data,key=lambda e:e["work"])
    pauses=v.calibration(defaultdict(list),j,path,events)
    for cycle in (1,2):
        for i in range(7):
            index=(cycle-1)*8+i
            cmd,stop=by["order"][index:index+2]
            x=cmd["x"]
            tick=cmd["step"]+1
            t=cmd["ns"]
            def inside(k):
                return [e for e in by[k] if e["x"]==x and t<=e["ns"]<stop["ns"]]
            def first(k,a=None):
                return next((e["ns"] for e in inside(k) if a is None or e["a"]==a),-1)
            got=inside("got")[0]
            hi=got["ns"]
            lo=hi-got["a"]
            check(got["step"]==tick and lo>=t and first("get")<=lo,"unmatched read")
            a,b=first("publish",2),first("enter",3)
            def overlap(start,end):
                return max(0,min(end,hi)-max(start,lo)) if min(start,end)>=0 else 0
            ring=inside("ring")
            full=first("publish",11)
            if cycle==1:
                check(len(ring)==9 and full>=t and first("post")>=ring[-1]["ns"],"neighbour")
            packet=inside("packet")
            one,=[e for e in data if e["step"]==tick]
            def after(k):return first(k)-t if first(k)>=0 else -1
            current=[r for r in by["regular"] if r["step"]==tick]
            check(len(current)==2 and {r["x"] for r in current}=={0,x},"peer")
            home=next(r for r in current if not r["x"])
            prior=next(r for r in reversed(by["regular"]) if r["step"]==tick-1 and r["b"]==home["b"])
            tables["span"].append(dict(job=j,cycle=cycle,x=x,tick=tick,worst=int(worst==one),work=one["work"],
                parked=one["park_ns"],sent=one["sent"],start=lo-t,got=hi-t,sync=hi-lo,gc=v.intersection(lo,hi,pauses),
                stage2=a-t if a>=0 else -1,stage3=b-t if b>=0 else -1,between=overlap(a,b),
                full=full-t if full>=0 else -1,ring=len(ring),neighbour=max(0,ring[-1]["ns"]-full) if ring and full>=0 else -1,
                tracking=after("tracked"),post=after("post"),publication=after("published"),send=after("send"),
                ack=after("ack"),packet=after("packet"),built=int(bool(inside("placed"))),
                home=home["ns"]-t,service_gap=home["ns"]-prior["ns"],during=int(lo<=home["ns"]<=hi)))


def report(root,out):
    path=root.parent/"297"
    tables=defaultdict(list)
    for j in prev.d.JOBS:spans(tables,j,path/"runs")
    for g in ["all",*prev.d.JOBS]:
        for cycle in (1,2):
            part=[r for r in tables["span"] if r["cycle"]==cycle and (g=="all" or g==r["job"])]
            tot=lambda k:sum(r[k] for r in part)
            tables["circuits"].append(dict(job=g,cycle=cycle,n=len(part),**{k:tot(k) for k in
               ("work","parked","sync","gc","between","built","worst","during")},
                maximum=max(r["sync"] for r in part),gap=max(r["service_gap"] for r in part),
                later=sum(r["home"]>=r["got"] for r in part),over=sum(r["sync"]>50000000 for r in part)))
    write(tables,out)


if __name__=="__main__":cli(report)
