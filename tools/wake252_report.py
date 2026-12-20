"""Verify signal location, real service, and altered histories for wake versus clock."""
from collections import Counter,defaultdict
from unittest.mock import patch
import json
import wake252_runs as d
import budget249_report as b
import edge250_report as edge
from budget249_report import check,read,write,cli,h,r


def waits(v,clock):
    branch=v["arm"]>=4
    result=v["outcome"]
    check(result in range(5) and (result!=0)==branch,"registration")
    check(not (clock and result==3),"placebo released")
    check(0<=v["elapsed"]<=v["extra"]-v["left"],"accounting")
    if branch:
        check(v["elapsed"]<v["extra"] and v["extra"]>=2_000_000 and v["normal"]<=0,"unsafe")
        if result in (1,3):check(v["arm"]==4,"publication lost")
        if result in (2,4):check(v["elapsed"]>=50_000,"premature timeout")
    else:check(not v["elapsed"],"unexpected wait")
    return ("skip","raced","spent","signal","timeout")[result]



def alignment(tables,j,path,trace,jobs):
    """Infer the JVM uptime origin from unrelated gaps. Never use wait duration as a clock."""
    import re
    raw=(path/(j+"-gc.txt")).read_text(encoding="ascii")
    pauses=[(int(end),int(seq),round(float(ms)*1e6)) for end,seq,ms in
            re.findall(r"\[(\d+)ns\]\[gc\] GC\((\d+)\) Pause [^\n]+? ([\d.]+)ms",raw) if float(ms)>=4]
    held=[v for v in trace if v["elapsed"]>=4_000_000]
    if not held:return
    marks=sorted(set(v[key] for v in jobs.values() for key in
                      "origin receive add pick ask wrap send run reply ack done".split()))
    gaps=[(a,z) for a,z in zip(marks,marks[1:]) if z-a>=4_000_000 and
           all(z<v["entry"]-200_000_000 or a>v["entry"]+v["elapsed"]+200_000_000 for v in held)]
    # Java timestamp gaps can include work before/after the safepoint.
    matches=[(end-z,seq,z,z-a,ms) for end,seq,ms in pauses for a,z in gaps
             if 0<=z-a-ms<=1_000_000 and 0<=end-z<marks[0]]
    if not matches:return
    def group(t):
        return [e for e in matches if abs(e[0]-t)<=250_000]
    def rank(t):
        return len({m[1] for m in group(t)})
    best=max(sorted({x[0] for x in matches}),key=rank)
    cluster=sorted(group(best))
    offset=cluster[len(cluster)//2][0]
    rival=max((rank(m[0]) for m in matches if abs(m[0]-best)>1_000_000),default=0)
    for delta,seq,right,width,ms in cluster:
        tables["anchors"].append(dict(job=j,seq=seq,end=right,gap=width,gc=ms,offset=delta))
    for v in held:
        finish=v["entry"]+v["elapsed"]
        end,seq,ms=min(pauses,key=lambda x:abs(x[0]-offset-finish))
        overlap=max(0,min(end-offset,finish)-max(end-offset-ms,v["entry"]))
        tables["pauses"].append(dict(job=j,step=v["step"],prior=v["prior"],entry=v["entry"],
              elapsed=v["elapsed"],left=v["left"],seq=seq,gc_end=end,gc_ns=ms,offset=offset,
              support=rank(best),rival=rival,residual=end-offset-finish,overlap=overlap))

def review(tables,j,path,jobs,groups):
    h.follow(tables,j,jobs,groups)
    b.turns(tables,j,path,jobs,groups)
    issue,trace=b.history(path,j)
    b.generations(tables,j,issue,jobs)
    b.queue(tables,j,path,trace)
    edge.summary(tables,list(edge.edges(path,j,jobs,groups)))
    batches={(v["ch"],v["batch"]):v for v in groups}
    stats=defaultdict(list)
    totals=Counter()
    examples=set()
    clock=j[0]=="1"
    turns=b.stages(read(path/(j+"-turn.csv.gz")))
    alignment(tables,j,path,turns,jobs)
    for v in turns:
        key=waits(v,clock)
        t=v["step"]
        totals[t]+=v["elapsed"]
        if key=="skip":continue
        item=jobs[v["prior"]]
        info=b.transfer(v,jobs,batches)
        nxt=batches.get((v["ch"],item["batch"]+1))
        before=v["entry"]
        exit_ns=before+v["extra"]-v["exit"]
        check(item["done"]<=before,"previous")
        phase="no_batch"
        if info["next_nonempty"]:
            check(nxt["first_run"]>=before+v["elapsed"],"during wait")
            phase=("early" if nxt["listen"]<before else "by_return" if nxt["listen"]<before+v["elapsed"]
                   else "after_check" if nxt["poll"]>exit_ns else "other")
            if key=="signal":check(nxt["listen"]<=before+v["elapsed"],"premature signal")
        s=(t-1)//128
        stats[s,key,phase].append(dict(ns=v["elapsed"],left=v["left"],returned=int(v["arm"]==4),**info))
        k=s,key,phase,info["direct"],info["late"]
        if k not in examples or v["elapsed"]>=4_000_000:
            examples.add(k)
            tables["handoffs"].append(dict(job=j,stage=s,reason=key,phase=phase,**v,**info,
                successor=nxt["first_id"] if info["next_nonempty"] else 0))
    for v in read(path/(j+"-handoff.csv.gz")):
        check(totals[v["step"]]==v["spin_ns"],"unreported time")
    for (s,key,phase),rows in sorted(stats.items()):
        a=sorted(v["ns"] for v in rows)
        tables["wake"].append(dict(job=j,stage=s,reason=key,phase=phase,
             **{k:sum(v[k] for v in rows) for k in rows[0] if k!="left"},
             p50_ns=a[(len(a)-1)//2],max_ns=a[-1],min_left_ns=min(v["left"] for v in rows)))
    check(clock or any(reason=="signal" for _,reason,_ in stats),"dead probe")


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    # Incomplete studies retain the exact runner checkpoint. Validate the original
    # plan and file hashes, checking #219 client identities for completed arms only.
    manifest=r.prev.f.old.manifest
    active=list(json.loads((path/"manifest.json").read_text(encoding="utf8"))["clients"])
    check(active in (d.JOBS,d.JOBS[:1]),"schedule prefix")
    def completed(path,names):
        meta=manifest(path,names)
        check(meta["jobs"]==d.JOBS,"original plan")
        return dict(meta,jobs=active)
    files=r.names(active)
    for j in active:
        files+=[j+"-"+k+".csv.gz" for k in ("pace233","retry234","life236","dispatch","handoff",
                                             "budget","turn","positions")]+[j+"-mode.txt",j+"-clock.txt"]
    with patch.object(r.prev.f.old,"manifest",completed):
        r.metadata(path,files,active,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    states=[]
    for j in active:
        check((path/(j+"-clock.txt")).read_text(encoding="ascii").strip()==
              "CLOCK "+str(j[0]=="1").lower(),"clock")
        result=h.one(tables,path,j,review=lambda t,j,w,g:review(t,j,path,w,g))
        states.append(b.positions(path,j,result[-1]))
    if active==d.JOBS:
        b.compare(tables,states[1],states[0])
        h.differences(tables,path,d.JOBS)
    write({k:v for k,v in tables.items() if v},out)


if __name__=="__main__":cli(report)
