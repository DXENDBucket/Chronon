"""Disjoint lower and upper boundaries for the observed generation task's own lifetime."""
from collections import defaultdict
import barrier258_runs as d
import scout256_report as s
from scout256_report import prev,check,cli


def point(v):
    z=v["c"]&0xffffffff
    return v["c"]>>32,z-(1<<32) if z>=1<<31 else z


def intervals(events):
    last=None
    stage=events[0]["b"]
    check(events[0]["event"]=="enqueue","missing enqueue")
    edges={"enqueue":"run","dependency":"resume","resume":"enqueue"}
    for v in events:
        if v["event"]!="dependency":check(v["b"]==stage,"stage changed")
        if last is not None:
            k=last["event"]
            check(v["event"] in (("dependency","done") if k=="run" else (edges[k],)),"unexpected state")
            dep=k=="dependency"
            a,b=point(last) if dep else (0,0)
            yield dict(state=k,start_ns=last["ns"],end_ns=v["ns"],elapsed=v["ns"]-last["ns"],
                       stage=last["b"] if dep else -1,x=a,z=b)
        last=v
    check(last["event"]=="done","incomplete task")


def audit(tables,j,path,result):
    s.audit(tables,j,path,result)
    events=prev.parse(path/f"{j}-visit.csv.gz")
    tasks=defaultdict(list)
    for v in events:
        if v["event"] in ("enqueue","run","dependency","resume","done","unknown"):
            tasks[(v["x"],v["a"])].append(v)
    check(tasks and not any(v["event"]=="unknown" for v in events),"unidentified wait")
    for v in tables["visit"]:
        if v["cycle"]!=1:continue
        site=v["x"]
        order=next(r["ns"] for r in events if r["x"]==site and r["event"]=="order")
        left=order+v["start"]
        right=order+v["got"]
        producer=next(r for r in events if r["event"]=="biomes" and r["x"]==site and r["ns"]>=order)
        eligible=[]
        for (x,i),group in tasks.items():
            if x!=site or group[0]["ns"]>right or group[-1]["ns"]<order:continue
            if group[0]["b"]!=11:continue
            rows=list(intervals(group))
            for row in rows:
                row["overlap"]=max(0,min(row["end_ns"],right)-max(row["start_ns"],left))
                tables["turns"].append(dict(site=x,task=i,**row))
            eligible.append((sum(r["overlap"] for r in rows),i,rows))
        check(eligible,"no FULL task")
        span,i,rows=max(eligible)
        tally={k:sum(v["overlap"] for v in rows if v["state"]==k)
               for k in ("enqueue","run","dependency","resume")}
        worst=max(rows,key=lambda r:r["overlap"])
        check(sum(tally.values())==span<=v["get_ns"],"timeline")
        tables["cause"].append(dict(site=site,step=v["step"],task=i,choices=len(eligible),
            caller=producer["a"],cx=producer["b"],cz=producer["c"],first3=producer["ns"]-order,
            get_ns=v["get_ns"],park_ns=v["park_ns"],**tally,other=v["get_ns"]-span,
            longest=worst["state"],duration=worst["overlap"],stage=worst["stage"],x=worst["x"],z=worst["z"]))


def report(root,out):
    extra=[f"{j}-unvisited{i}.{suffix}" for j in d.JOBS for i in (8,9) for suffix in ("txt","bin")]
    prev.report(root,out,d,s.leases,extra,audit)


if __name__=="__main__":cli(report)
