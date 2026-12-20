"""Locate the observed publication, player query, send and client application on the same visit."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import visit255_report as v
from visit255_report import check,write,cli


def visits(tables,j,path):
    raw=v.parse(path/(j+"-visit.csv.gz"))
    recv=v.read(path/(j+"-receive.csv.gz"))
    by=defaultdict(lambda:defaultdict(list))
    order=[]
    for e in raw:
        by[e["x"]][e["event"]].append(e)
        if e["event"]=="order":order.append(e)
    check(len(order)==248 and order[-1]["x"]==0,"orders")
    links={}
    for x in range(32,225,32):
        links.update(v.link(by[x]["send"],[r for r in recv if r["x"]==x]))
    previous={}
    for a,b in zip(order,order[1:]):
        x,t=a["x"],a["step"]
        if not x:continue
        q=by[x]
        lo,hi=a["ns"],b["ns"]
        def pick(k):return v.first(q,k,lo,hi)
        def step(e):return e["step"]-t if e else -1
        def delay(e):return e["ns"]-lo if e else -1
        prior=previous.get(x)
        unload=v.first(q,"unload",prior["ns"],lo) if prior else None
        previous[x]=a
        got,send,sim,player=map(pick,("got","send","simulate","player"))
        check(player and player["step"]==t+1 and player["a"]==x*32+21 and got,"position or get")
        full=next((e for e in q["publish"] if lo<=e["ns"]<hi and e["a"]==11),None)
        frame=links.get(send["ns"]) if send else None
        accepted=frame and frame["accepted"]
        margin=b["epoch"]-frame["epoch"] if accepted else None
        ready=int(margin is not None and margin>0)
        tables["window"].append(dict(job=j,phase=(t-1)//128,step=t,x=x,dwell=step(b),
            revisit=t-prior["step"] if prior else -1,unloaded=int(bool(unload)),elapsed=hi-lo,
            full=step(full),full_ns=delay(full),get_ns=got["a"],send=step(send),send_ns=delay(send),
            sim=step(sim),sim_ns=delay(sim),linked=int(bool(frame)),accepted=int(bool(accepted)),
            send_margin=hi-send["ns"] if send else -1,margin=margin if accepted else "",
            timely=ready,joint=ready*int(bool(sim)),instant_joint=int(bool(send and sim))))
    check(len([e for e in tables["window"] if e["job"]==j])==217,"remote visits")


def aggregate(tables,groups):
    for label,jobs in groups.items():
        for phase in range(1,6):
            data=[r for r in tables["window"] if r["job"] in jobs and r["phase"]==phase]
            def count(k):return sum(r[k]>=0 for r in data)
            def total(k):return sum(r[k] for r in data)
            def same(k):return sum(r[k]==0 for r in data)
            between=[r for r in data if r["send"]>=0 and r["full"]>=0]
            tables["boundary"].append(dict(series=label,phase=phase,n=len(data),unloaded=total("unloaded"),
                full=count("full"),same=same("full"),sent=count("send"),same_send=same("send"),
                sent_next=sum(r["send"]==1 for r in data),paired=len(between),
                between_ns=sum(r["send_ns"]-r["full_ns"] for r in between),
                already=sum(r["full"]==0 and r["send"]==1 for r in data),sim=count("sim"),
                get_ns=total("get_ns"),linked=total("linked"),accepted=total("accepted"),
                timely=total("timely"),joint=total("joint"),instant_joint=total("instant_joint")))


def report(root,out):
    path=root.parent/"287/runs"
    tables=defaultdict(list)
    m=json.loads((path/"manifest.json").read_text(encoding="utf8"))
    for j in m["jobs"]:
        for key in ("visit","receive"):
            name=f"{j}-{key}.csv.gz"
            check(hashlib.sha256((path/name).read_bytes()).hexdigest()==m["files"][name],"input")
        visits(tables,j,path)
    aggregate(tables,{"original":["0BM","2BM","4BM"],"circuit":["1BM","3BM","5BM"],
                      **{j:[j] for j in m["jobs"]}})
    write(tables,out)


if __name__=="__main__":cli(report)
