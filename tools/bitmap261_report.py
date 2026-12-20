"""Recreate each original region mask and check the coordinates consumed by each task."""
from collections import defaultdict
import bitmap261_runs as d
import barrier258_report as b
from barrier258_report import check,cli,prev


def clipped(mask,rx,rz,q):
    x,z,r=q["x"]-32*rx,q["z"]-32*rz,q["r"]
    if not mask:return 0
    return int(any(mask>>(j*32+i)&1 for j in range(max(z-r,0),min(z+r,31)+1)
                   for i in range(max(x-r,0),min(x+r,31)+1)))


def region_stats(tables,j,path):
    def load(name):
        for v in prev.p.records(path/f"{j}-{name}.csv.gz"):
            yield {k:int.from_bytes(bytes.fromhex(x),"little") if k=="bits" else int(x) for k,x in v.items()}
    regions={v["id"]:v for v in load("regions")}
    slots=defaultdict(list)
    for s in load("slots"):
        slots[s["region"]].append(s)
    calls={q["id"]:q for q in load("calls")}
    joins=defaultdict(list)
    by_region=defaultdict(list)
    for e in load("joins"):
        joins[e["id"]].append(e)
        by_region[e["region"]].append(e)
    check(regions and set(slots)==set(by_region)==set(regions) and set(calls)==set(joins),"unmatched work")
    for i,v in sorted(regions.items()):
        rows=slots[i]
        rx,rz=v["rx"],v["rz"]
        check(v["request"]<=v["begin"]<=v["end"] and len(rows)==1024,"incomplete scan")
        mask=0
        end=v["begin"]
        for k,s in enumerate(rows):
            x,z=s["x"],s["z"]
            check((x//32,z//32)==(rx,rz) and (z%32)*32+x%32==k,"unexpected slot order")
            check(end<=s["request"]<=s["enter"]<=s["exit"]<=s["returned"]<=v["end"],"slot clock")
            end=s["returned"]
            check(s["kind"] in (1,2,3) and s["old"] in (-1,0,1),"source")
            if s["old"]==1:mask|=1<<k
            if s["parsed"]:
                check(s["slot"] and s["bytes"]>0 and
                      s["storage"]<=s["read"]<=s["parse"]<=s["parsed"]<=s["exit"],"file path")
        check(mask==v["bits"],"mask")
        elapsed=lambda l,r:sum(s[r]-s[l] for s in rows)
        parts=dict(queue=elapsed("request","enter"),service=elapsed("enter","exit"),wake=elapsed("exit","returned"))
        waiters=by_region[i]
        tables["regions"].append(dict(id=i,worker=v["worker"],rx=rx,rz=rz,
            columns=len(rows),old=mask.bit_count(),pending=sum(s["kind"]==2 for s in rows),
            deletes=sum(s["kind"]==1 for s in rows),storage=sum(s["kind"]==3 for s in rows),
            occupied=sum(s["slot"]!=0 for s in rows),channel=sum(s["bytes"] for s in rows),
            reads=sum(s["read"]>0 for s in rows),parses=sum(s["parsed"]>0 for s in rows),
            decode=elapsed("parse","parsed"),cross=sum(s["io"]!=v["thread"] for s in rows),
            executors=len({s["io"] for s in rows}),calls=len(waiters),blocked=sum(not e["done"] for e in waiters),
            first=v["request"],startup=v["begin"]-v["request"],span=v["end"]-v["begin"],
            **parts,other=v["end"]-v["begin"]-sum(parts.values())))
    for i,q in calls.items():
        events=joins[i];r=q["r"];x=q["x"];z=q["z"]
        wanted=[(a,c) for a in range((x-r)//32,(x+r)//32+1) for c in range((z-r)//32,(z+r)//32+1)]
        end=q["begin"]
        hit=0
        for k,e in enumerate(events):
            region=regions[e["region"]]
            a,c=region["rx"],region["rz"]
            check(not hit and (a,c)==wanted[k] and region["worker"]==q["worker"],"join order")
            check(end<=e["begin"]<=e["end"]<=q["end"] and region["end"]<=e["end"],"query clock")
            end=e["end"]
            hit=clipped(region["bits"],a,c,q)
            if not e["done"]:
                tables["waiters"].append(dict(tick=q["tick"],task=q["task"],id=i,x=x,z=z,r=r,region=region["id"],
                    rx=a,rz=c,begin=e["begin"],end=end,wall=end-e["begin"],after=end-region["end"]))
        check(hit==q["old"] and (hit or len(events)==len(wanted)),"original decision")
    return calls,joins,regions


def audit(tables,j,path,result):
    b.audit(tables,j,path,result)
    calls,joins,regions=region_stats(tables,j,path)
    events=prev.parse(path/f"{j}-visit.csv.gz")
    for c in tables["cause"]:
        v=next(x for x in tables["visit"] if x["cycle"]==1 and x["x"]==c["site"])
        t=next(x["ns"] for x in events if x["event"]=="order" and x["x"]==c["site"])
        start=t+v["start"]
        end=t+v["got"]
        work=[]
        for i,q in calls.items():
            if q["task"]!=c["task"]:continue
            for e in joins[i]:
                l=max(start,e["begin"]);h=min(end,e["end"])
                if h>l:work.append((h-l,i,e["region"],q["x"],q["z"]))
        total=sum(a[0] for a in work)
        check(total<=c["get_ns"],"double counted blocker")
        longest,i,k,x,z=max(work,default=(0,-1,-1,0,0))
        tables["critical"].append(dict(site=c["site"],step=c["step"],task=c["task"],get_ns=c["get_ns"],
            same_task=total,joins=len(work),other=c["get_ns"]-total,longest=longest,call=i,region=k,x=x,z=z))


def report(root,out):
    extra=[f"{j}-unvisited{i}.{suffix}" for j in d.JOBS for i in (8,9) for suffix in ("txt","bin")]
    extra.extend(f"{j}-{k}.csv.gz" for j in d.JOBS for k in d.LOG)
    prev.report(root,out,d,b.s.leases,extra,audit)


if __name__=="__main__":cli(report)
