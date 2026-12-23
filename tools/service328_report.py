"""Join real queue observations to the clock selected at the original server gate."""
from collections import defaultdict,Counter
from pathlib import Path
from statistics import median
from unittest.mock import patch
import tempfile
from reply325_report import a,q,p,old,check,write,cli,passes,read
import service328_runs as d

DETAIL=("lanes328","samples328","phases328")

def ints(path,j,name):
    for r in read(path,j,name):yield {k:int(v) for k,v in r.items()}

def inspect(t,j,path,trace):
    with patch.object(a.r.prior.d,"early",lambda _:True):
        a.r.inspect(t,j,path)
    a.queues(t,j,path)
    events=a.v.parse(path/f"{j}-visit.csv.gz")
    q.recheck(t,j,events)
    periods=passes(j,path,trace)
    p.summarize(t,j,periods)
    m,=ints(path,j,"bridge328")
    arm=int(j[0])%2
    check(m["enabled"]==arm and m["trace"]==trace and m["ports"]==m["sites"]==3 and
          (m["fast"]>0)==bool(arm) and m["fast"]+m["ordinary"]>0 and min(m.values())>=0,"bridge")
    t["arms328"].append(dict(job=j,**m))
    if trace:diagnose(t,j,path,events,periods,m)

def compare(root,out,runner):
    meta=a.baseline(root)
    if root.resolve()==runner.EXP.resolve():
        check(meta["rebuilt_seed_sha256"]==d.lab.digest(a.d.EXP/"baseline/state.json") and
              meta["preparation_sha256"]==d.lab.digest(Path(d.diag.factory318.__file__)),"seed")
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp=Path(folder)
        extra=[key+".csv.gz" for key in ("bridge328",*(d.DETAIL if runner.TRACE else ()))]
        def gather(t,j,path):inspect(t,j,path,runner.TRACE)
        a.rebuild(root,tmp,runner,gather,extra=extra,families={"ordinary":q.PAIRS[:len(runner.JOBS)//2]})
        if not (tmp/"episodes.csv").exists():
            (tmp/"episodes.csv").write_bytes((d.EXP.parent/"323/episodes.csv").read_bytes().splitlines()[0]+b"\n")
        old.stats(tmp,out,runner.JOBS,runner.TRACE)
        for k in old.COMMON+("arms328",)+(DETAIL if runner.TRACE else ()):
            src=tmp/(k+".csv")
            if src.exists():(out/src.name).write_bytes(src.read_bytes())

def report(root,out):compare(root,out,d)

def ordered(e):
    check(0<e["pick"]<=e["send"]<=e["offer"]<=e["added"]<=e["listen"]<=e["all"],"publication")
    check(e["offer"]<=e["head"]<=e["take"]<=e["run"]<=e["all"],"execution")
    check(0<=e["empty"]<=e["previous"]<=e["head"] and e["mainAfter"]>=e["mainBefore"],"prior")
    if e["depth"]:
        check(e["depth"]>0 and e["allow"]==-1 and e["gate"]==0,"nested poll")
    else:check(e["allow"]==1 and e["head"]<=e["gate"]<=e["take"],"eligibility")
    check(e["left"]==0 and e["sites"]==17 and e["ch"] in (1,2,3),"observers")
    if e["denied"]:
        limit=e["denyExtra"] if e["denyChoice"] else e["denyNormal"]
        check(limit<=e["denyRead"]<=e["denied"],"refusal")
    if e["gateClock"]:
        limit=e["lastExtra"] if e["lastSelection"] else e["lastNormal"]
        check(e["gateClock"]<=max(e["passed"],e["denied"])<=e["head"] and
              (e["gateClock"]<limit)==(e["passed"]>e["denied"]),"selected deadline")

def evidence(e,windows,stops):
    from bisect import bisect_left
    begin,end=e["added"],e["head"]
    scan=fail=done=part=0
    windows_seen=[]
    i=bisect_left(stops,begin)
    while i<len(windows) and windows[i][0]<end:
        opened,closed,w=windows[i]
        span=max(0,min(end,closed)-max(begin,opened))
        if span:windows_seen.append(f'{w["frame"]}/{opened}/{closed}')
        scan+=span
        if begin<opened and closed<end:
            fail+=w["refused"]
            done+=w["unload"]
        else:part+=1
        i+=1
    # Strict order only. If add and observation overlap the lower bound is zero.
    flip=e["previous"]==e["empty"] and e["empty"]<e["switched"]<e["offer"]
    split=flip and e["selection"]==1 and e["normal"]<e["switched"] and begin<e["extra"]
    return dict(cross=int(e["step"]!=e["runStep"]),lower=max(0,end-begin),upper=end-e["offer"],
        delay=e["run"]-e["send"],after=e["run"]-end,prepare=e["send"]-e["pick"],
        scan=scan,spans=" ".join(windows_seen),failed=fail,unloaded=done,partial=part,polls=e["mainAfter"]-e["mainBefore"],
        flip=int(flip),split=int(split),late=int(begin<e["denied"]<end),
        prior=int(begin<e["previous"]<end),regular=int(begin<e["lastMain"]<end),
        updateFirst=int(begin<e["update"]<end))

def diagnose(t,j,path,events,periods,m):
    def stamps(k):return [e["ns"] for e in events if e["event"]==k and e["x"]==1]
    stops=stamps("qClose")
    windows=list(zip(stamps("qOpen"),stops,periods,strict=True))
    check(all(a<=b<=c for (a,b,_),(c,_,_) in zip(windows,windows[1:])),"windows")
    counts=Counter()
    history={}
    groups=defaultdict(list)
    first=[]
    for e in ints(path,j,"watch328"):
        ordered(e)
        k=e["ch"]
        prev=history.get(k)
        if prev:
            check(prev["scans"]<e["scans"] and prev["head"]<=e["previous"] and
                  prev["run"]<=e["head"],"order")
            if prev["batch"]==e["batch"]:
                check(prev["pos"]+1==e["pos"] and prev["added"]<=e["send"] and
                      all(prev[x]==e[x] for x in ("n","pickStep","pick","listen","all")),"within batch")
            else:
                check(prev["pos"]==prev["n"] and prev["all"]<=e["pick"] and
                      prev["batch"]<e["batch"] and e["pos"]==1,"batch turn")
        else:check(e["pos"]==1,"first")
        history[k]=e
        counts[(k,e["fast"],int(e["depth"]>0))]+=1
        if e["pos"]!=1 or not 2<=e["step"]<=1536:continue
        row=dict(job=j,**e,**evidence(e,windows,stops))
        first.append(row)
        groups[(e["step"]-1)//128].append(row)
    check(all(e["pos"]==e["n"] for e in history.values()),"last")
    for (k,fast,nested),n in sorted(counts.items()):
        t["lanes328"].append(dict(job=j,ch=k,fast=fast,nested=nested,items=n))
    for fast,name in enumerate(("ordinary","fast")):
        check(sum(n for (k,f,h),n in counts.items() if f==fast)==m[name],"request count")
    for stage,group in sorted(groups.items()):
        for label,part in (("all",group),("long",[r for r in group if r["delay"]>=10_000_000])):
            if not part:continue
            sums={x:sum(r[x] for r in part) for x in ("cross","flip","split","late","prior","regular",
                "updateFirst","prepare","delay","lower","upper","after","scan","failed","unloaded","partial")}
            t["phases328"].append(dict(job=j,phase=stage,label=label,batches=len(part),
                races=sum(r["added"]>=r["head"] for r in part),
                median=median(r["delay"] for r in part),worst=max(r["delay"] for r in part),**sums))
    # Retain the long, crossing and split-deadline cases plus their immediate neighbors, and all of step 641.
    keep=set()
    for i,r in enumerate(first):
        if r["delay"]>=10_000_000 or r["cross"] or r["split"] or r["step"]==641:keep.update((i-1,i,i+1))
    t["samples328"].extend(r for i,r in enumerate(first) if i in keep)

if __name__=="__main__":cli(report)
