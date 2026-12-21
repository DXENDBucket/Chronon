"""Offline progress bounds. Only already observed messages enter the server estimators."""
from collections import defaultdict
from pathlib import Path
from revision290_report import v,check,write,read,cli
from use306_report import frames,items
from feedback307 import pending
from first307_runs import JOBS


def replay(t,j,path):
    ev=v.parse(path/f"{j}-visit.csv.gz")
    client=v.parse(path/f"{j}-intent.csv.gz")
    fs=list(frames(ev,read(path/f"{j}-receive.csv.gz")))
    check(all(r["accepted"] for r in fs),"cannot infer success on rejected terrain")
    who,={r["b"] for r in ev if r["event"]=="regular" and r["x"]>0}
    actual={e["value"]:e["serial"] for e in items(client,"accept")}
    check(len(actual)==len(items(client,"position"))==len(items(ev,"position")),"coverage")
    # Count only ordered centre packets, excluding the return to the stationary player.
    pos={}
    ping={}
    seen=acked=echo=0
    extra=False
    origin=[]
    service=[]
    for e in ev:
        k,x,n,now=e["event"],e["x"],e["ns"],e["epoch"]
        if k in ("regular","extra") and e["b"]==who:
            extra=k=="extra"
            if not 129<=e["step"]<=768:continue
            low,high=pending(fs,n,now)
            check(0<=low<=high<=seen and acked<=seen and echo<=seen,"count")
            row=dict(job=j,step=e["step"],ns=n,epoch=now,extra=int(extra),sent=seen,
                     batch=(e["c"]>>16)&65535,position=seen-acked,echo=seen-echo,
                     combined=seen-max(acked,echo),low=low,high=high,
                     resumed=sum(origin[seen-low:]),regular=low-sum(origin[seen-low:]))
            t["prior"].append(row)
            service.append(row)
        if k=="send" and x:
            check(n==fs[seen]["sent"],"stream sequence")
            origin.append(int(extra))
            seen+=1
        if k=="position":
            key=e["a"]
            check(key not in pos and actual[key]==seen,"position crosses a replacement")
            pos[key]=seen
        if k=="ack" and e["b"] in pos:
            acked=max(acked,pos[e["b"]])
        if k=="ping" and x==1:ping[e["a"]]=seen
        if k=="pong" and x==1:echo=max(echo,ping[e["a"]])
    check(seen==len(fs) and len(service)>=640,"input")
    # Client and server gaps between the same adjacent accepted position messages.
    cp=items(client,"position")
    sp=items(ev,"position")
    check([e["position"] for e in cp]==[e["a"] for e in sp],"ids")
    for a,b,c,d in zip(cp,cp[1:],sp,sp[1:]):
        client_ns=b["ns"]-a["ns"]
        server_ns=d["ns"]-c["ns"]
        t["gaps"].append(dict(job=j,visit=a["visit"],first=a["position"],last=b["position"],
             start=c["step"],end=d["step"],delta=client_ns-server_ns,client=client_ns,
             server=server_ns,changes=b["serial"]-a["serial"]))
    for section,start,end in [("all",129,768),("last",641,768)]:
        segment=[s for s in service if start<=s["step"]<=end]
        peak=max(segment,key=lambda r:r["low"])
        pressure=[s for s in segment if s["low"]>=2]
        clear=[s for s in segment if s["high"]==0]
        inside=[(i,r) for i,r in enumerate(fs) if start<=r["step"]<=end]
        t["phase"].append(dict(job=j,section=section,n=len(segment),frames=len(inside),
            extra=sum(origin[i] for i,_ in inside),first=pressure[0]["step"] if pressure else -1,
            peak=peak["low"],at=peak["step"],regular=peak["regular"],resumed=peak["resumed"],
            wall=segment[-1]["ns"]-segment[0]["ns"],last=segment[-1]["low"],
            spill=fs[-1]["epoch"]-items(ev,"order")[-1]["epoch"]))
        for k in ("batch","position","echo","combined"):
            t["estimate"].append(dict(job=j,section=section,source=k,n=len(segment),busy=len(pressure),
                silent=sum(s[k]==0 for s in pressure),short=sum(s[k]<2 for s in pressure),
                under=sum(s[k]<s["low"] for s in segment),clear=len(clear),
                false_alarm=sum(s[k]>=2 for s in clear),stale=sum(s[k]>0 for s in clear),
                peak=max(s[k] for s in segment),last=segment[-1][k]))


def report(root,out):
    t=defaultdict(list)
    for j in JOBS:replay(t,j,root.parent/"307/runs")
    write(t,out)


if __name__=="__main__":cli(report)
