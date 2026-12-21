"""Join FIFO batch receipts to remote centres independent of the client's main-thread stamp."""
from collections import deque
from pathlib import Path
from revision290_report import v,check,read
from use306_report import frames,items
from first307_runs import JOBS


def audit(t,series,j,events,fs):
    who,={e["b"] for e in events if e["event"]=="regular" and e["x"]>0}
    open_batch=None
    pending=None
    n=0
    rows=[]
    for e in events:
        k=e["event"]
        if k=="send" and e["x"]:
            check(open_batch is not None and fs[n]["sent"]==e["ns"],"missing batch")
            open_batch.append((n,e))
            n+=1
        if e["b"]!=who or k not in ("regular","extra","finish","feedback"):continue
        ack=(e["c"]>>16)&65535
        if pending is None:pending=deque([] for _ in range(ack+(k=="feedback")))
        if k in ("regular","extra"):
            check(open_batch is None,"nested")
            open_batch=[]
            extra=k=="extra"
        if k=="finish":
            check(open_batch is not None,"no start")
            if ack>len(pending):
                pending.append([(i,s,extra) for i,s in open_batch])
            else:check(not open_batch,"no batch")
            open_batch=None
        if k=="feedback":
            for i,s,extra in pending.popleft():
                f=fs[i]
                rows.append(dict(series=series,job=j,id=i+1,step=s["step"],extra=int(extra),x=s["x"],
                                 reply=e["step"],sent=s["epoch"],receipt=e["epoch"],application=f["epoch"],
                                 roundtrip=e["ns"]-s["ns"],after=f["epoch"]-e["epoch"]))
        check(ack==len(pending),"feedback sequence")
    check(not pending and open_batch is None and [r["id"] for r in rows]==list(range(1,len(fs)+1)),"drain")
    t["batch"].extend(rows)
    for section,group in [("all",rows),("last",[r for r in rows if r["step"]>=641])]:
        t["received"].append(dict(series=series,job=j,section=section,n=len(group),
                extra=sum(r["extra"] for r in group),early=sum(r["after"]>5000000 for r in group),
                max_after=max(r["after"] for r in group),max_roundtrip=max(r["roundtrip"] for r in group)))


def previous(t):
    for j in JOBS:
        path=Path(__file__).resolve().parents[1]/"experiments/307/runs"
        events=v.parse(path/f"{j}-visit.csv.gz")
        audit(t,307,j,events,list(frames(events,read(path/f"{j}-receive.csv.gz"))))
