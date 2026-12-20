"""Replay a complete server run and locate real main-channel publication relative to the next check."""
from collections import defaultdict

import borrow251_runs as d
import budget249_report as b
import edge250_report as edge
from budget249_report import check,read,write,cli,h,r

ROUTES=("invalid","early","margin","busy","pool","incomplete","borrow","veto","empty")


def timing(v,prior,nxt,info,active):
    entry,opened,begin,end,mode=(v[k] for k in ("entry","open","begin","finish","route"))
    extra=entry+v["extra"]
    normal=entry+v["normal"]
    check(prior["ack"]<=opened<=prior["done"]<=entry,"not this ack")
    check(mode in (1,2,3,4,6,7,8) and
          min(3,mode)==(1 if opened<normal else 2 if extra-opened<2_000_000 else 3),"window")
    if mode>=4:
        check(opened<=begin<=end<=prior["done"],"not in mailbox submission")
    else:check(begin==end==0,"unexpected dispatch")
    if mode>=6:
        check(active and extra-begin>=2_000_000 and end<extra,"unsafe dispatch")
    if mode==6:
        check(v["arm"]==3,"not returned")
        if info["next_nonempty"]:
            check(begin<=nxt["poll"]<=nxt["listen"]<=end<=entry<=nxt["first_run"],"inline service")
    if not info["next_nonempty"]:return "no_batch"
    check(prior["ack"]<=nxt["schedule"]<=opened and nxt["first_run"]>=entry,"reentry")
    if nxt["listen"]<=entry:return "ready"
    if nxt["poll"]>extra-v["exit"]:return "after_check"
    if nxt["poll"]>entry:return "in_check"
    return "overlap"


def review(tables,j,path,jobs,groups):
    b.turns(tables,j,path,jobs,groups)
    h.follow(tables,j,jobs,groups)
    issue,trace=b.history(path,j)
    b.generations(tables,j,issue,jobs)
    b.queue(tables,j,path,trace)
    edge.summary(tables,list(edge.edges(path,j,jobs,groups)))
    batches={(v["ch"],v["batch"]):v for v in groups}
    stats=defaultdict(list)
    examples=set()
    for v in b.stages(read(path/(j+"-turn.csv.gz"))):
        t=v["step"]
        item=jobs[v["prior"]]
        nxt=batches.get((v["ch"],item["batch"]+1))
        info=b.transfer(v,jobs,batches)
        tag=timing(v,item,nxt,info,j[1]=="A")
        duration=v["finish"]-v["begin"]
        key=(t-1)//128,ROUTES[v["route"]],tag
        stats[key].append(dict(ns=duration,left=v["extra"],**info))
        k=key+(info["direct"],info["late"])
        if k not in examples and v["route"]>=3:
            examples.add(k)
            tables["handoffs"].append(dict(job=j,stage=key[0],action=key[1],phase=tag,**v,**info,
                successor=nxt["first_id"] if nxt and info["next_nonempty"] else 0))
    for (s,route,phase),rows in sorted(stats.items()):
        a=sorted(v["ns"] for v in rows)
        tables["owner"].append(dict(job=j,stage=s,route=route,phase=phase,
              **{k:sum(v[k] for v in rows) for k in rows[0] if k!="left"},
              median_ns=a[(len(a)-1)//2],max_ns=a[-1],min_left=min(v["left"] for v in rows)))
    if j[1]=="A":check(any(mode=="borrow" for _,mode,_ in stats),"no first stage")


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    files=r.names(d.JOBS)
    for j in d.JOBS:
        files+=[j+"-"+k+".csv.gz" for k in ("pace233","retry234","life236","dispatch","handoff",
                                             "budget","turn","positions")]+[j+"-mode.txt"]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    states={}
    for j in d.JOBS:
        result=h.one(tables,path,j,review=lambda t,j,w,g:review(t,j,path,w,g))
        states[j[1]]=b.positions(path,j,result[-1])
    check(not any(q["spin_ns"] for q in tables["gates"]),"spin")
    b.compare(tables,states["B"],states["A"])
    h.pairs(tables,d.JOBS)
    h.differences(tables,path,d.JOBS)
    write(tables,out)


if __name__=="__main__":cli(report)
