"""Rebuild the archived backlog stage and check the distinctions behind its decision."""
from pathlib import Path
import tempfile
from beyond_interference import ROOT,verify,trials,rows,check
from empty287_report import FAMILIES
from reopen288_runs import JOBS

REPORTS=("lap285","circuit286","empty287","reopen288")


def total(records,key):
    return sum(int(v[key]) for v in records)


def diagnostic(n):
    a=rows(n,"age")
    f=rows(n,"fate")
    r=rows(n,"rolled")
    w=rows(n,"oldwin")
    ops=rows(n,"rotation")
    jobs={v["job"] for v in a}
    check(len(jobs)==2 and len(a)==len(f)==len(r)==26,"tracing")
    for j in sorted(jobs):
        def one(data):return [v for v in data if v["job"]==j]
        out=one(ops)
        check(total(one(f),"revived")==total(one(a),"withdrawn")==total(out,"expired"),"revival")
        check(total(one(a),"n")==total(out,"issued")==total(one(f),"consumed") and
              total(one(f),"closed")==total(out,"removed") and
              total(one(r),"oldwins")==len(one(w)) and
              total(one(r),"stale")+total(one(r),"present")==total(out,"refused"),"issue or close")
        print(n,j,"claims, revived, former winners, longest ticket (steps)",
              total(out,"issued"),total(out,"expired"),len(one(w)),max(int(v["longest_ticket"]) for v in one(a)))
    if n==285:
        check(len(w)==1894 and sum(v["save"]=="2" for v in w)==202,"saved by old callback")
        witness=rows(n,"witness")
        check(len(witness)==890 and total(witness,"polls")-total(witness,"marked")==292825539 and
              all(total(witness,k)==0 for k in ("cut","post_ready","post_removed","post_saved")),"inert suffix")
        for v in ops:
            if v["phase"]=="5":
                check(int(v["issued"])==int(v["removed"])>0 and v["unload"]==v["pending"]=="0","different work")
        check(len(rows(n,"prior"))==10 and any(v["job"]=="3BM" and v["alloc"]=="42710454216"
              for v in rows(n,"prior")),"prior")
        q=rows(n,"crossing")
        check(all(any(v["task"]==task and v["source"]==node and v["unique"]=="1" and int(v["sort_ns"])>20*10**9
              for v in q) for task,node in [("72680","72190"),("67106","64447")]),"dependency")


def results():
    worlds=trials(287,10)
    ops=rows(287,"rotation")
    marks=rows(287,"witness")
    t=rows(287,"interval")
    check(len(t)==15360 and len(ops)==130 and len(rows(287,"stay"))==2170 and
          len(rows(287,"paired"))==35 and len(rows(287,"groups"))==6,"workload")
    for j,v in worlds.items():
        frames=[c for c in t if c["job"]==j]
        events=[c for c in marks if c["job"]==j]
        check([int(c["step"]) for c in frames]==list(range(1,1537)) and
              total(frames[:768],"unload")==int(v["unloads"]) and
              total(frames[768:],"alloc")==int(v["tail_B"]),"clock")
        check(all(c["cut"]==str(int(j[0])%2) and int(c["quota"])<=0 and
              c["staged"]=="0" and c["post_removed"]=="0" for c in events),"gate")
        check(total(frames,"cut")==total(events,"cut") and total(frames,"offered")==len(events),"activation")
        check(total([c for c in ops if c["job"]==j],"issued")==total(
              [c for c in ops if c["job"]==j],"expired")+total([c for c in ops if c["job"]==j],"removed"),"drain")
    times=rows(287,"timeliness")
    check(len(times)==2170,"remote coverage")
    for phase,expected in ((4,[(91,3),(103,41)]),(5,[(0,0),(0,0)])):
        for arm,(before,joint) in enumerate(expected):
            jobs={p[arm] for p in FAMILIES["ordinary"]}
            selected=[v for v in times if int(v["phase"])==phase and v["job"] in jobs]
            check(len(selected)==(168 if phase==4 else 336) and total(selected,"frame")==before and
                  total(selected,"joint")==total(selected,"joint5")==joint,"client and simulation")
            if phase==5:
                check(total(selected,"accepted")==total(selected,"mapped")==total(selected,"sends")==
                      (327 if arm else 4),"arrival")
    for study,pairs in FAMILIES.items():
        for arm in (0,1):
            jobs={pair[arm] for pair in pairs}
            r,=[c for c in rows(287,"groups") if c["study"]==study and int(c["arm"])==arm]
            points=[c for c in rows(287,"contact") if c["job"] in jobs]
            check(len(points)==int(r["attempts"])==7*len(jobs) and total(points,"saved")==int(r["saved"]) and
                  int(r["work"])==sum(int(r[k]) for k in ("player","unload","outside","engine","rest")) and
                  int(r["n"])==len(jobs)*768 and int(r["main_unload"])==int(r["unloading"]),"work")
            for ms in (100,250,500,1000,5000):
                check(sum(0<=int(c["effect"])<=ms*10**6 for c in points)==int(r["by"+str(ms)]),"deadline")
            print(study,arm,"mean ms",round(float(r["mean_ms"]),3),"by 250, 500, ever",r["by250"],r["by500"],
                  r["saved"],"of",len(points),"unloads",r["unloading"],"late GB",round(int(r["tail_B"])/1e9,2))


def restore():
    q=rows(288,"restart")
    check(len(q)==4 and len(rows(288,"site"))==28 and {r["job"] for r in q}==set(JOBS),"worlds")
    for v in q:
        built=sum(int(r["saved"]) for r in rows(287,"action") if r["job"]==v["trial"])
        check(JOBS[v["job"]]==(int(v["source"]),v["trial"]) and int(v["built"])==built==7-int(v["left"]) and
              v["physical"]=="40960" and v["native"]=="0" and v["users"]=="2","restored")
    print("cold, in world and held",total(q,"built"),total(q,"left"))
    for n,size in ((285,2),(287,10),(288,4)):
        guard=rows(n,"guard")
        check(len(guard)==len({(r["job"],r["client"]) for r in guard})==2*size and
              all(int(r["grab"])>0 for r in guard),"mouse")
        print(n,len(guard),"clients, suppressed grab/warp",total(guard,"grab"),total(guard,"warp"))


if __name__=="__main__":
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temp:verify(Path(temp),REPORTS,285,{})
    trials(285,2)
    diagnostic(285)
    orders=rows(286,"ordered")
    check(len(orders)==410 and total(orders,"flip")==160 and len(rows(286,"boundary"))==16,"orders")
    diagnostic(287)
    results()
    restore()
