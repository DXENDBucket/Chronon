"""Recheck the real priority channel, both kinds of FULL future, and the independent drive."""
from collections import Counter,defaultdict
from pathlib import Path
from unittest.mock import patch
import csv,gzip,tempfile
import dispatch245_report as channel
import holder322
import lease322_report as old
from lease322_report import a,q,p,check,write,cli
import reply325_runs as d

def read(path,j,stem):
    with gzip.open(path/f"{j}-{stem}.csv.gz","rt",encoding="ascii") as f:
        yield from csv.DictReader(f)

def passes(j,path,trace):
    # #321 observed no asynchronous rearms. Here an outstanding ticket can be off the FIFO.
    main=[w for w in p.r.core.read(path/f"{j}-lap.csv.gz") if w["world"]==1 and 1<=w["step"]<=1536]
    pre=[w for w in main if w["step"]==1]
    check(pre and not any(r["refused"] for r in pre),"warmup")
    main=main[len(pre)-1:]
    check([w["step"] for w in main]==[*range(1,770),*range(769,1537)],"pass order")
    ev=p.v.parse(path/f"{j}-visit.csv.gz")
    def world(kind):return [e for e in p.items(ev,kind) if e["x"]==1]
    stamps=zip(world("qOpen"),world("qClose"),world("quota322"),strict=True)
    cmds={e["step"]:e for e in p.items(ev,"order")}
    check(len(cmds)==248,"route")
    prev=main[0]
    station=0
    rows=[]
    for index,(w,(a1,b,q1)) in enumerate(zip(main[1:],stamps,strict=True),2):
        t=w["step"]
        check(t==a1["step"]==b["step"]==q1["step"] and a1["ns"]<=q1["ns"]<=b["ns"] and
            a1["b"]==w["initial"]==prev["open"] and b["b"]==w["polls"],"clock")
        before=w["initial"]+w["issued"]-w["queued"]
        after=w["open"]-w["remaining"]
        check(w["initial"]+w["issued"]==w["removed"]+w["expired"]+w["open"] and
              w["forced"]==max(0,w["queued"]-2000) and w["polls"]>=w["forced"] and
              w["polls"]==w["refused"]+w["removed"]+w["expired"] and
              w["refused"]==w["gen"] and not (w["cut"] or w["disabled"]),"account")
        check(0<=w["waiting"]<=w["refused"] and 0<=after<=before+w["waiting"] and
              0<=before<=prev["open"]-prev["remaining"]+w["issued"],"off-queue balance")
        revive=prev["staged"]+w["issued"]-w["pending"]
        check(0<=revive<=prev["staged"] and w["pending"]==w["staged"]+w["removed"],"reactivation")
        denied=int(w["queued"]>0 and not w["polls"])
        scan,gate=q1["a"],q1["b"]
        check(q1["c"]==int(j[0])%2+2*int(trace) and scan in (-1,0,1) and gate in (0,1)
              and denied==int(w["queued"]>0 and gate==0 and w["forced"]==0),"move or gate")
        cmd=cmds.get(t)
        if cmd:check(b["ns"]<=cmd["ns"],"command before end")
        rows.append(dict(job=j,frame=index,tick=t,station=station,next=cmd["x"] if cmd else -1,
            to_command=cmd["ns"]-b["ns"] if cmd else -1,duration=b["ns"]-a1["ns"],
            scan=scan,gate=gate,no_poll=denied,revived=revive,off_start=before,off_end=after,
            **{k:w[k] for k in ("initial","checked","held","issued","pending","queued","forced","polls","refused",
                                  "waiting","expired","removed","unload","open","staged","remaining")}))
        prev=w
        if cmd:station=cmd["x"]
    return rows

def inspect(t,j,path,trace):
    with patch.object(a.r.prior.d,"early",lambda _:True):
        a.r.inspect(t,j,path)
    a.queues(t,j,path)
    q.recheck(t,j,a.v.parse(path/f"{j}-visit.csv.gz"))
    p.summarize(t,j,passes(j,path,trace))
    row,=read(path,j,"move325")
    m={k:int(v) for k,v in row.items()}
    arm=int(j[0])%2
    check(m["changed"]==arm and m["sites"]==2 and (m["moved"]>0)==bool(arm)
          and min(m.values())>=0 and m["moved"]+m["copied"]>0,"move or counters")
    t["moves"].append(dict(job=j,**m))
    if trace:
        with patch.object(holder322,"match",lambda *args:diagnose(path,*args)):
            holder322.ledger(t,j,path)

def compare(root,out,runner):
    meta=a.baseline(root)
    if root.resolve()==runner.EXP.resolve():
        check(meta["rebuilt_seed_sha256"]==d.lab.digest(a.d.EXP/"baseline/state.json") and
              meta["preparation_sha256"]==d.lab.digest(Path(d.diag.factory318.__file__)),"seed")
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp=Path(folder)
        extra=[key+".csv.gz" for key in ("move325",*(d.DETAIL if runner.TRACE else ()))]
        def gather(t,j,path):inspect(t,j,path,runner.TRACE)
        a.rebuild(root,tmp,runner,gather,extra=extra,families={"ordinary":q.PAIRS[:len(runner.JOBS)//2]})
        if not (tmp/"episodes.csv").exists():
            (tmp/"episodes.csv").write_bytes((d.EXP.parent/"323/episodes.csv").read_bytes().splitlines()[0]+b"\n")
        old.stats(tmp,out,runner.JOBS,runner.TRACE)
        for k in old.COMMON+("moves",)+(DETAIL if runner.TRACE else ()):
            src=tmp/(k+".csv")
            if src.exists():(out/src.name).write_bytes(src.read_bytes())

def report(root,out):compare(root,out,d)

DETAIL=("generations","references","dependencies","failures","outstanding","dispatch","paths",
        "answers","evidence","blocking","choices","shadow","shared325","period325","leases325")

def classify(events,w,work):
    k=w["task"],w["seq"]
    def one(group):
        row,=group
        return row
    start=one(e for e in events if e["event"]=="wait" and (e["task"],e["seq"])==k)
    end=one(e for e in events if e["event"]=="answer" and (e["task"],e["seq"])==k)
    check(start["fid"]==end["fid"] and all(e["node"]==w["source"] for e in events),"wrong Future")
    lo=w["start_ns"]
    callback=lo+w["until_continuation_ns"]
    check(lo<=start["ns"]<=callback<=end["ns"]<=lo+w["span_ns"],"continuation clock")
    fid=end["fid"]
    answer=end["result"]
    producer=retired=won=-1
    if any(e["event"]=="handle" for e in events):
        h=one(e for e in events if e["event"]=="handle")
        check(h["ns"]<=start["ns"] and all(e["event"] in ("handle","wait","answer") for e in events),
              "future has two owners")
        producer=h["work"]
        p=work[producer]
        check(p["source"]==w["source"] and answer==1 and p["start_ns"]<=h["ns"],"handle outcome")
        origin="handle"
    else:
        check(any(e["event"]=="slot" and e["ns"]<=start["ns"] for e in events),"no slot")
        e=one(e for e in events if e["event"] in ("drop","publish") and e["result"])
        won=e["ns"]
        if e["event"]=="drop":
            reason=one(x for x in events if x["event"]=="retire" and x["ns"]<=won)
            check(answer==2 and reason["ns"]<=callback and reason["result"] in (1,2),"not unloaded")
            retired=reason["ns"]
            origin="downgrade" if reason["result"]==1 else "recheck"
        else:
            check(answer==1 and e["work"] in work and work[e["work"]]["source"]==w["source"],"slot success")
            producer=e["work"]
            origin="published"
    return dict(task=k[0],seq=k[1],node=w["source"],x=w["x"],z=w["z"],fid=fid,origin=origin,
        result=answer,work=producer,start=w["returned"],cancel=w["cancel"],resumed=w["resumed"],
        start_ns=lo,span_ns=w["span_ns"],retire_ns=retired,callback_ns=callback,
        complete_return_ns=won,submit_to_run_ns=w["submit_to_run_ns"])

def replies(t,j,path,waits,work):
    groups=defaultdict(list)
    pending={}
    handles=set()
    count=Counter()
    ended=False
    last=-1
    for raw in read(path,j,"reply325"):
        e={k:int(v) if k!="event" else v for k,v in raw.items()}
        event=e["event"]
        check(not ended and e["ns"]>=last,"reply time")
        last=e["ns"]
        if event=="end":
            check(e["result"]==7,"missing hook")
            ended=True
            continue
        check(event in ("handle","retire","drop","publish","slot","wait","answer") and
              e["fid"]>0 and e["node"]>0,"reply field")
        groups[e["fid"]].append(e)
        count[event]+=1
        if event in ("drop","publish"):count[event+"_won"]+=e["result"]
        if event=="handle":
            check(e["work"] not in handles and work[e["work"]]["source"]==e["node"],"unbound production")
            handles.add(e["work"])
        if event=="wait":
            key=e["task"],e["seq"]
            check(key not in pending,"duplicate wait")
            pending[key]=e["fid"]
    check(ended and handles==work.keys() and count["answer"]==count["wait"] and
          count["drop"]==count["retire"],"open observations")
    answers=[]
    for w in waits:
        if w["level"]!=11:continue
        fid=pending.pop((w["task"],w["seq"]))
        ans=classify(groups[fid],w,work)
        answers.append(ans)
        t["answers"].append(dict(job=j,**ans))
    check(not pending,"missing FULL dependency")
    t["evidence"].append(dict(job=j,**{k:count[k] for k in
        ("handle","slot","retire","drop_won","publish_won","answer")},
        **{k:sum(a["origin"]==k for a in answers) for k in ("downgrade","recheck","published")},
        direct=sum(a["origin"]=="handle" for a in answers),long=sum(a["span_ns"]>=10**9 for a in answers)))
    return answers

def blocking(t,j,v,ans,batches,members,refs):
    ranks=v["ranks"]
    last=v["batch"]-1
    stop=batches[last]
    check(stop["pick"]==v["pick"] and stop["rank"]==v["rank"],"selection")
    lost=[]
    for (a,_,rank),(b,_,_) in zip(ranks,ranks[1:]+[(last,0,0)]):
        for batch in batches[a:b]:
            check(batch["rank"]<=rank,"incorrect choice")
            lost.append((batch,rank))
    check(len(lost)==last-ranks[0][0],"choice coverage")
    tail=[x for x in lost if 641<=x[0]["t"]<=768]
    lo=v["add"]
    hi=v["pick"]
    def span(a,b):return max(0,min(hi,b)-max(lo,a))
    prior=run=pack=body=feedback=0
    for b in batches[max(0,ranks[0][0]-1):last]:
        ack=max(b["listen"],b["ack"])
        check(b["pick"]<=b["first_run"]<=ack<=b["all"]<=hi,"batch boundaries")
        if b["pick"]<=lo:prior+=span(b["pick"],b["all"])
        run+=span(b["pick"],b["first_run"])
        pack+=span(b["pick"],b["offer"])
        body+=span(b["first_run"],ack)
        feedback+=span(ack,b["all"])
    other=hi-lo-run-body-feedback
    check(other>=0,"overlapping batches")
    held=[h for h in refs if h["task"]==ans["task"] and
          h["acq_ns"]<=ans["start_ns"]<=ans["callback_ns"]<=h["rel_ns"]]
    t["blocking"].append(dict(job=j,task=ans["task"],seq=ans["seq"],work=v["full"],node=v["node"],
        old_holders=len(held),added=v["added"],chosen=v["chosen"],called=v["called"],batch=v["batch"],
        first=v["initial"],final=v["rank"],moves=v["moves"],higher=sum(w["rank"]<r for w,r in lost),
        equal=sum(w["rank"]==r for w,r in lost),high5=sum(w["rank"]<r for w,r in tail),
        equal5=sum(w["rank"]==r for w,r in tail),enqueue_ns=lo-v["origin"],wait_ns=hi-lo,
        prior_ns=prior,run_queue_ns=run,packing_ns=pack,offered_ns=run-pack,work_or_listen_ns=body,feedback_ns=feedback,other_ns=other,
        selected_to_run_ns=v["run"]-hi))
    for label,group in (("tail",tail[-1:]),("last",lost[-1:]),("won",[(stop,v["rank"])])):
        for b,r in group:
            group_ids=members[b["ch"],b["batch"]]
            check((v["id"] in group_ids)==(label=="won"),"winner")
            t["choices"].append(dict(job=j,work=v["full"],phase=label,batch=b["batch"],tick=b["t"],
                want=r,rank=b["rank"],items=b["size"],mask=b["kind"],ids=" ".join(map(str,group_ids)),
                schedule=b["schedule"],poll=b["poll"],pick=b["pick"],offer=b["offer"],first_run=b["first_run"],
                ack=b["ack"],listen=b["listen"],all=b["all"]))

def diagnose(path,t,j,refs,waits,producers,cancelled,actual):
    work={w["work"]:w for w in actual}
    answers=replies(t,j,path,waits,work)
    jobs,times,batches=channel.raw(path,j)
    mapped=channel.summarize(t,j,jobs,times,batches,producers)
    streams=defaultdict(list)
    members=defaultdict(list)
    for b in batches:streams[b["ch"]].append(b)
    for v in jobs.values():members[v["ch"],v["batch"]].append(v["id"])
    for ids in members.values():ids.sort(key=lambda i:jobs[i]["ask"])
    timelines=defaultdict(Counter)
    for b in batches:
        group=[jobs[k] for k in members[b["ch"],b["batch"]]]
        check(len(group)==b["size"],"wrong batch")
        b["offer"]=min(v["send"] for v in group)
        check(b["pick"]<=b["offer"]<=b["first_run"],"dispatch order")
        z=timelines[b["ch"],b["t"]]
        z["batches"]+=1
        z["items"]+=b["size"]
        z["full"]+=sum(v["kind"]==0 for v in group)
        z["packing"]+=b["offer"]-b["pick"]
        z["offered"]+=b["first_run"]-b["offer"]
        z["body"]+=max(b["listen"],b["ack"])-b["first_run"]
        z["feedback"]+=b["all"]-max(b["listen"],b["ack"])
    for ch in sorted(streams):
        pending=0
        for tick in range(-1,1538):
            z=timelines[ch,tick]
            s=times[ch,tick]
            pending+=s["add"]-z["items"]
            check(pending>=0 and pending==s.get("end",pending) and s["pick"]==z["batches"],"per-tick queue")
            t["period325"].append(dict(job=j,ch=ch,tick=tick,added=s["add"],pending=pending,**{
                k:z[k] for k in ("batches","items","full","packing","offered","body","feedback")}))
        check(not pending,"still queued")
    intervals=defaultdict(list)
    for ans in answers:
        intervals[ans["node"]].append(ans)
        if ans["work"]>=0 and ans["span_ns"]>=10**9:
            v=mapped[ans["work"]]
            blocking(t,j,v,ans,streams[v["ch"]],members,refs)
    for node,group in intervals.items():
        for a1 in group:
            if a1["origin"]!="handle":continue
            others=[a for a in group if a["result"]==2 and
                    a1["start_ns"]<=a["start_ns"]<=a["callback_ns"]<a1["callback_ns"]]
            for a2 in others:
                check(a1["fid"]!=a2["fid"],"impossible shared future")
                t["shadow"].append(dict(job=j,node=node,work=a1["work"],direct=a1["task"],direct_id=a1["fid"],
                    start=a1["start"],cancel=a1["cancel"],end=a1["resumed"],slot=a2["task"],slot_id=a2["fid"],
                    requested=a2["start"],retired=a2["resumed"],gap_ns=a1["callback_ns"]-a2["callback_ns"]))
        for slot in group:
            if slot["origin"]!="published":continue
            direct,=[a for a in group if a["origin"]=="handle" and a["work"]==slot["work"]]
            check(direct["fid"]!=slot["fid"] and direct["result"]==slot["result"]==1,"shared use")
            t["shared325"].append(dict(job=j,node=node,work=slot["work"],direct=direct["task"],slot=slot["task"],
                direct_id=direct["fid"],slot_id=slot["fid"],start=direct["start"],cancel=direct["cancel"],
                later=slot["start"],published=slot["resumed"],resumed=direct["resumed"],
                callback_gap_ns=direct["callback_ns"]-slot["callback_ns"]))
    late={x["task"] for x in answers if x["origin"]=="handle" and 0<=x["cancel"]<641
          and x["start"]<641 and mapped[x["work"]]["added"]<641 and mapped[x["work"]]["chosen"]>768}
    active=[h for h in refs if h["task"] in late and h["start"]<641 and h["end"]>768]
    held={(h["node"],h["generation"]) for h in active}
    failed=[e for e in t["failures"] if e["job"]==j and 641<=e["tick"]<=768]
    t["leases325"].append(dict(job=j,queued_cancelled=len(late),with_refs=len({h["task"] for h in active}),
        holders=len(held),failed_holders=len({e["node"] for e in failed}),attempts=sum(e["failures"] for e in failed),
        covered=sum(e["failures"] for e in failed if (e["node"],e["generation"]) in held)))
    queued=[v for v in mapped.values() if v["added"]<=640 and v["chosen"]>768]
    t["outstanding"].append(dict(job=j,batches=len(batches),requests=len(jobs),full=len(work),
        refs=len(refs),waits=len(waits),cancelled=len(cancelled),unselected=len(queued),
        released=max((e["end"] for e in refs),default=-1),final=max(b["last"] for b in batches)))

if __name__=="__main__":cli(report)
