"""Follow real outbound buffer entries through their first covering addFlush."""
from collections import defaultdict,Counter
from unittest.mock import patch
import flush314_runs as d
import phase313_report as phase
import cohort314
from marker311_report import previous,resources,first,prev,core,v,window,check,actions,write,items,cli

FAMILIES={"ordinary":prev.old.PAIRS[:3],"off":prev.old.PAIRS[3:4],"slow":prev.old.PAIRS[4:]}
q=prev.old.q


def edges(events,n,detail):
    calls=items(events,"netWrite")
    buffers=items(events,"buffered")
    wanted=[x for i in range(1,n+1) for x in (i,-i)] if detail else []
    check([e["x"] for e in calls]==[e["x"] for e in buffers]==wanted,"missing event-loop identity")
    writes={e["x"]:e for e in calls}
    queued={e["x"]:e for e in buffers}
    covering={}
    for e in items(events,"flushEdge"):
        check(e["x"]==len(covering)+1 and e["x"]<=e["a"]<=n and e["b"]>0 and e["c"]>0,"outbound order")
        for i in range(e["x"],e["a"]+1):
            check(queued[i]["ns"]<=e["ns"] and 0<queued[i]["b"]<=e["b"] and
                  0<queued[i]["c"]<=e["c"],"flush before buffer")
            covering[i]=e
    check(len(covering)==n*detail,"missing flush")
    return writes,queued,covering


def pipeline(t,j,events,series=314):
    def get(name):return [r for r in t[name] if r["job"]==j]
    line=list(phase.join(series,get("pass"),get("frame"),get("batch"),get("transit")))
    writes,queued,covering=edges(events,len(line),d.detailed(j))
    starts=[e for e in events if e["event"]=="send" and e["x"]]
    for i,(r,s,a,b) in enumerate(zip(line,starts,items(events,"submitted"),items(events,"cut"),strict=True),1):
        extra=int(r["phase"]!="inside")
        check(i==a["x"]==b["x"]==r["id"] and a["b"]==b["c"]==extra and
              s["ns"]<=a["ns"]<=b["ns"] and s["step"]==r["step"]==a["step"]==b["step"],"submission")
        check(a["a"]==b["a"] and b["b"]==int(b["a"] or (extra and d.early(j))),"batch switch")
        row=dict(**r,arm=int(d.early(j)),original=b["a"],actual=b["b"],changed=b["b"]-b["a"],
                 prepare=a["ns"]-s["ns"],close=b["ns"]-a["ns"])
        t["alignment"].append(row)
        if not d.detailed(j):continue
        w,m,f=writes[i],queued[i],covering[i]
        end=queued[-i]
        check(a["a"]==w["a"] and b["b"]==writes[-i]["a"] and
              a["ns"]<=w["ns"]<=m["ns"]<=writes[-i]["ns"]<=end["ns"] and
              b["ns"]<=writes[-i]["ns"],"actual write order")
        if not a["a"]:check(end["ns"]<=f["ns"],"incomplete batch at flush")
        if b["b"] and not a["a"]:check(end["b"]==f["b"] and end["c"]==f["c"],"missed immediate flush")
        t["pipeline"].append(dict(**row,dispatch=w["ns"]-a["ns"],encode=m["ns"]-w["ns"],
            finish=end["ns"]-m["ns"],wait=f["ns"]-m["ns"],to_flush=f["ns"]-s["ns"],
            relative_flush=f["ns"]-s["ns"]-r["gap"],residual=r["wire"]-(f["ns"]-s["ns"]),
            centre_size=m["a"],older=w["b"],pending=w["c"],pieces=f["b"],size=f["c"],
            centres=f["a"]-f["x"]+1,lead=f["ns"]-end["ns"]))
    check(any(r["phase"]=="before" for r in line),"no pre-service")


def effects(t,j,events):
    def for_job(k):return [a for a in t[k] if a["job"]==j]
    orders=items(events,"order")
    frames={r["visit"]:r for r in for_job("frame") if r["trigger"]}
    identity={r["id"]:r for r in for_job("alignment")}
    trace={r["id"]:r for r in for_job("pipeline")}
    clicks={r["visit"]:r for r in for_job("order")}
    race={r["visit"]:r for r in for_job("race")}
    positions={r["a"]:r for r in items(events,"position")}
    for a in for_job("action"):
        i=a["visit"]
        cmd=orders[i-1]
        f=frames.get(i)
        check((i in clicks)==bool(f) and cmd["x"]==a["x"],"attempt identity")
        r=identity[f["serial"]] if f else {}
        w=trace.get(r.get("id"),{})
        o=clicks.get(i,{})
        correction=race.get(i,{})
        need=positions.get(o.get("required"))
        stamp=f["sent"] if f else -1
        if f:
            check(need and r["x"]==a["x"] and f["epoch"]-cmd["epoch"]==a["apply"],"needed position")
            if correction:check(need["ns"]==correction["change"],"wrong correction")
        t["attempt"].append(dict(job=j,arm=int(d.early(j)),visit=i,step=a["step"],x=a["x"],cycle=a["z"]-2,
            phase=r.get("phase","none"),id=r.get("id",-1),changed=r.get("changed",0),status=a["status"],
            saved=a["saved"],required=o.get("required",""),current=o.get("current",""),
            serial_gap=(need["ns"]-stamp) if f else "",collision=correction.get("stage",""),
            client_delta=o.get("client_delta",""),send=stamp-cmd["ns"] if f else -1,
            buffered=w.get("wait",""),wire=r.get("wire",""),handoff=r.get("handoff",""),
            apply=a["apply"],ack=a["ack"],packet=a["packet"],use=a["use"],exit=a["exit"]))
    path={r["step"]:r for r in for_job("path")}
    line={r["step"]:r for r in for_job("window")}
    start=orders[0]
    for seconds in (8,16,24,32):
        deadline=start["ns"]+seconds*1000000000
        epoch=start["epoch"]+seconds*1000000000
        eligible=sent=on_time=together=safe=used=0
        for a,b in zip(orders,orders[1:]):
            if not a["x"] or a["ns"]>=deadline:continue
            eligible+=1
            p=path[a["step"]]
            r=line[a["step"]]
            sent+=0<=p["send"]<deadline-a["ns"]
            used+=0<=p["use"]<deadline-a["ns"]
            if not r["accepted"]:continue
            margin=r["margin"]-max(0,b["epoch"]-epoch)
            sim=0<=p["sim"]<deadline-a["ns"]
            on_time+=margin>0
            together+=margin>0 and sim
            safe+=margin>5000000 and sim
        t["fixed"].append(dict(job=j,arm=int(d.early(j)),seconds=seconds,visits=eligible,
            sent=sent,timely=on_time,joint=together,guarded=safe,used=used,
            finish=orders[-1]["ns"]-start["ns"],tail=events[-1]["ns"]-orders[-1]["ns"]))


def inspect(t,j,path,series=314):
    with patch.object(prev.d,"active",lambda job:True),patch.object(previous.d,"slow",d.slow),patch.object(
            previous.d,"detailed",d.detailed):
        previous.inspect(t,j,path)
    events=v.parse(path/f"{j}-visit.csv.gz")
    for r in t["batch"]:
        if r["job"]==j:r["series"]=series
    pipeline(t,j,events,series)
    effects(t,j,events)
    cohort314.service(t,j,events)
    cohort314.ring(t,j,events,v.parse(path/f"{j}-intent.csv.gz"))
    # Without the transit trace, system intervals still have CPU counts but no per-frame samples.
    resources(t,j,path,events)


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    inspect(t,j,path)
    print(j,t["bricks"][0],t["receiver"][0],Counter((r["phase"],r["original"],r["changed"]) for r in t["alignment"]))
    before=[r for r in t["pipeline"] if r["phase"]=="before"]
    print("before p50 us",[(k,q([a[k] for a in before],.5)//1000) for k in ("wire","wait","residual")],flush=True)


def report(root,out):
    with patch.object(core,"actions",actions):
        prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz","intent.csv.gz","transit.csv.gz","machine.csv.gz"],inspect)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    cohort314.report(out,FAMILIES)


if __name__=="__main__":cli(report)
