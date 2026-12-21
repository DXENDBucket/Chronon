"""Verify actual publication and per-sender service. Check triggered attempts independently of successful sends."""
from collections import defaultdict
from pathlib import Path
import release297_runs as d
import resume296_report as old
from resume296_report import actions,window,check,cli,v


def verify(tables,j,path,enabled):
    events=v.parse(path/f"{j}-visit.csv.gz")
    audit=[e for e in events if e["event"] in ("producer","published","chance")]
    for i,e in enumerate(audit):
        if e["event"]=="producer":
            if e["a"]:continue
            f=audit[i+1]
            check(e["c"] and not e["b"] and f["event"]=="published" and f["a"]==f["b"]==1 and
                  f["x"]==e["x"] and f["ns"]>=e["ns"],"producer or visibility changed")
            tables["publication"].append(dict(job=j,step=e["step"],x=e["x"],producer=e["ns"],published=f["ns"],
                delay=f["ns"]-e["ns"],invisible=e["c"],owner=f["a"],same=f["b"]))
        elif e["event"]=="published":
            check(i and audit[i-1]["event"]=="producer" and not audit[i-1]["a"],"unmatched publication")
    # A centre can join the old tracking set after a new command has completed.
    # Follow the actual offer until removal. Never assign it to a later visit by X alone.
    current=None
    pending={}
    closed=[]
    for e in events:
        key=e["event"]
        x=e["x"]
        if key=="applied":current=x
        if not (x in range(32,225,32)):continue
        if key=="offer" and not e["a"] and e["c"]:
            check(x not in pending,"duplicate centre")
            pending[x]=dict(job=j,x=x,step=e["step"],offered=e["ns"],target=current,
                sender=e["b"],not_current=int(current!=x),published=-1,chance=-1)
        if key=="published":
            check(x in pending,"not offered")
            pending[x]["published"]=e["ns"]
        if key=="chance":
            check(x in pending and pending[x]["sender"]==e["b"],"different owner")
            pending[x]["chance"]=e["ns"]
        if key in ("take","forget") and e["a"]==0 and e["c"]:
            p=pending.pop(x)
            check(p["sender"]==e["b"] and e["ns"]>=p["offered"],"wrong removal")
            closed.append(p|dict(result=key,finish=e["ns"],age=e["ns"]-p["offered"]))
    check(not pending and closed,"unresolved centre")
    tables["lifetime"].extend(closed)
    data=[a for a in tables["path"] if a["job"]==j]
    resumed=[a for a in tables["pass"] if a["job"]==j and a["extra"]]
    released=[a for a in tables["publication"] if a["job"]==j]
    check(released and all(a["x"] in range(32,225,32) for a in released),"never witnessed readiness")
    # Keep the largest complete intervals even when the transfer itself was short.
    pauses=v.calibration(defaultdict(list),j,path,events)
    def source(k):return old.read(path/f"{j}-{k}.csv.gz")
    intervals=old.prev.prior.split(source("loop"),source("cover"))
    for top in sorted(intervals,key=lambda x:-x["work"])[:8]:
        group=[r for r in events if r["step"]==top["step"]]
        fetch=next((r for r in group if r["event"]=="got"),None)
        blocked=fetch["a"] if fetch else 0
        overlap=v.intersection(fetch["ns"]-blocked,fetch["ns"],pauses) if fetch else 0
        tables["peaks"].append(dict(job=j,**{k:top[k] for k in ("step","work","cpu","alloc","player","park_ns",
          "unload","outside","engine","rest","sent","byte_out","task_n","send_ns")},
          x=fetch["x"] if fetch else -1,sync=blocked,sync_gc=overlap,
          extra=sum(e["event"]=="extra" for e in group)))
    for via in (6,7):
        matches=[p for p in data if p["via"]==via]
        available=[p for p in matches if p["why"]==0]
        tables["route"].append(dict(job=j,via=via,n=len(matches),idle=len(available),
            emitted=sum(e["extra"]==1 for e in available),
            instant=sum(e["wait"]>=0 and e["wait"]<1000000 for e in available),
            next_ns=sum(e["wait"] for e in available if e["wait"]>=0),
            first=sum(e["phase"]==1 for e in available),
            timely=sum(e["timely"] for e in available),joint=sum(e["joint"] for e in available)))
    if enabled:check(resumed and all(r["sent"]>0 for r in resumed),"empty continuation after publication")
    check(len(data)==217,"all remote commands")


def inspect(tables,j,path):
    old.audit(tables,j,path)
    verify(tables,j,path,d.active(j))


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["receiver"][0],t["bricks"][0],len(t["publication"]),t["route"])



def paired(out):
    # Classify by the same movement command, never by the time of the winning reply.
    # Include misses. Conditional latencies and deadline wins have different denominators.
    tables=defaultdict(list)
    path={(r["job"],int(r["step"])):r for r in old.rows(out/"path.csv")}
    for title,pairs in old.FAMILIES.items():
        for left,right in pairs:
            steps=sorted(t for j,t in path if j==left)
            check(steps==sorted(t for j,t in path if j==right) and len(steps)==217,"paired input")
            for t in steps:
                a,b=path[left,t],path[right,t]
                check(all(a[k]==b[k] for k in ("x","phase","dwell","gap")),"changed schedule")
                row=dict(group=title,left=left,right=right,step=t,phase=int(a["phase"]),x=a["x"],dwell=a["dwell"],gap=a["gap"])
                for k in ("tracked","opportunity","send","apply","use"):
                    l,r=int(a[k]),int(b[k])
                    row[k]=r-l if min(l,r)>=0 else ""
                for k in ("timely","joint"):
                    row[k]=int(b[k])-int(a[k])
                row["placed"]=int(b["action"]=="use")-int(a["action"]=="use")
                row["margin"]=int(b["exit"])-int(a["exit"])
                row["extra"]=b["extra"]
                tables["difference"].append(row)
        for phase in [-1,*range(1,6)]:
            data=[r for r in tables["difference"] if r["group"]==title and (phase==-1 or r["phase"]==phase)]
            for k in ("tracked","opportunity","send","apply","use"):
                diff=[r[k] for r in data if r[k]!=""]
                tables["paired"].append(dict(group=title,phase=phase,metric=k,total=len(data),both=len(diff),
                    early=sum(r< -5000000 for r in diff),late=sum(r>5000000 for r in diff),
                    median=old.q(diff,.5) if diff else "",p95=old.q(diff,.95) if diff else "",
                    timely_won=sum(r["timely"]>0 for r in data),timely_lost=sum(r["timely"]<0 for r in data),
                    joint_won=sum(r["joint"]>0 for r in data),joint_lost=sum(r["joint"]<0 for r in data),
                    build_won=sum(r["placed"]>0 for r in data),build_lost=sum(r["placed"]<0 for r in data)))
    old.write(tables,out)


def report(root,out):
    old.compare(root,out,d,old.FAMILIES,inspect=inspect)
    paired(out)


if __name__=="__main__":cli(report)
