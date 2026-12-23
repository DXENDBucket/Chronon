"""Align every unload pass, queue opportunity, and command, preserving both invocations numbered 769."""
from collections import defaultdict
import json
from admission318_report import r,check,items,v,write,cli
from retry319_report import d

def passes(j,path,traced=None):
    raw=r.core.read(path/f"{j}-lap.csv.gz")
    main=[w for w in raw if w["world"]==1 and 1<=w["step"]<=1536]
    # Preheat shares the stamp 1. Only the final exit is the predecessor of the first traced pass.
    pre=[w for w in main if w["step"]==1]
    check(pre and not any(r["refused"] for r in pre),"unobserved warmup")
    main=main[len(pre)-1:]
    check([w["step"] for w in main]==[*range(1,770),*range(769,1537)],"pass order")
    ev=v.parse(path/f"{j}-visit.csv.gz")
    def world(kind):return [e for e in items(ev,kind) if e["x"]==1]
    stamps=list(zip(world("qOpen"),world("qClose"),world("retry" if traced is None else "quota322"),strict=True))
    check(len(stamps)==len(main)-1,"missing timings")
    cmds={e["step"]:e for e in items(ev,"order")}
    check(len(cmds)==248,"route")
    prev=main[0]
    station=0
    rows=[]
    for index,(w,(a,b,q)) in enumerate(zip(main[1:],stamps,strict=True),2):
        t=w["step"]
        check(t==a["step"]==b["step"]==q["step"] and a["ns"]<=q["ns"]<=b["ns"] and
            a["b"]==w["initial"]==prev["open"] and b["b"]==w["polls"],"link")
        check(w["initial"]+w["issued"]==w["removed"]+w["expired"]+w["open"] and
              w["forced"]==max(0,w["queued"]-2000) and w["polls"]>=w["forced"] and
              w["polls"]==w["refused"]+w["removed"]+w["expired"] and
              w["refused"]==w["gen"] and not (w["cut"] or w["waiting"] or w["disabled"]),"account")
        revive=prev["staged"]+w["issued"]-w["pending"]
        check(0<=revive<=prev["staged"] and w["pending"]==w["staged"]+w["removed"],"reactivation")
        denied=int(w["queued"]>0 and not w["polls"])
        if traced is None:
            check(q["a"]==w["gen"] and q["b"]==q["a"]*q["c"],"old rearm")
            scan=gate=-1
        else:
            scan,gate=q["a"],q["b"]
            check(q["c"]==int(j[0])%2+2*int(traced) and scan in (-1,0,1) and gate in (0,1),
                  "probe or queue")
            check(denied==int(w["queued"]>0 and gate==0 and w["forced"]==0),"first gate")
        cmd=cmds.get(t)
        if cmd:check(b["ns"]<=cmd["ns"],"command before end")
        rows.append(dict(job=j,frame=index,tick=t,station=station,next=cmd["x"] if cmd else -1,
            to_command=cmd["ns"]-b["ns"] if cmd else -1,duration=b["ns"]-a["ns"],
            scan=scan,gate=gate,no_poll=denied,revived=revive,
            **{k:w[k] for k in ("initial","checked","held","issued","pending","queued","forced","polls","refused",
                                  "expired","removed","unload","open","staged","remaining")}))
        prev=w
        if cmd:station=cmd["x"]
    return rows

def summarize(t,j,records):
    # Tick 769 has two adjacent invocations. Episodes use the union for a tick, not an extra idle tick.
    by=defaultdict(list)
    for row in records:by[row["tick"]].append(row)
    t["passes"].extend(records)
    failures=sorted(tick for tick,group in by.items() if any(w["refused"] for w in group))
    episodes=[]
    for tick in failures:
        if not episodes or tick>episodes[-1][-1]+1:episodes.append([])
        episodes[-1].append(tick)
    for series in episodes:
        start=series[0]
        first=next(r for r in by[start] if r["refused"])
        prev=records[first["frame"]-3]
        part=[w for n in series for w in by[n]]
        t["episodes"].append(dict(job=j,start=start,end=series[-1],ticks=len(series),station=first["station"],
            previous=prev["tick"],queued=prev["queued"],no_poll=prev["no_poll"],staged=prev["staged"],
            revived=first["revived"],expired=first["expired"],surviving=first["open"],pending=first["staged"],
            failed=sum(r["refused"] for r in part),tail=sum(r["refused"] for r in part if 641<=r["tick"]<=768),
            unloaded=sum(r["unload"] for r in part)))
    for a,b in zip(records,records[1:]):
        if a["no_poll"] or b["revived"] or a["tick"] in (455,555,559):
            t["transition"].append(dict(job=j,tick=a["tick"],station=a["station"],next=a["next"],
                scan=a["scan"],gate=a["gate"],issued=a["issued"],queued=a["queued"],no_poll=a["no_poll"],
                polls=a["polls"],left=a["staged"],revived=b["revived"],expired=b["expired"],open=b["open"],
                refused=b["refused"],after=b["tick"],duration=a["duration"],to_command=a["to_command"]))

def report(root,out):
    path=root.parent/"319"/"runs"
    if not path.is_dir():path=d.EXP/"runs"
    m=json.loads((path/"manifest.json").read_bytes())
    data=defaultdict(list)
    for j in d.JOBS:
        for k in ("lap","visit"):
            key=f"{j}-{k}.csv.gz"
            check(d.lab.digest(path/key)==m["files"][key],"319 input")
        summarize(data,j,passes(j,path))
    check(len(data["episodes"])==14,"episodes")
    write(data,out)

if __name__=="__main__":cli(report)
