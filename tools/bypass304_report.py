"""Rebuild the two players' storage, first use, ordinary service and drain with no dispatch shortcut."""
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
import bypass304_runs as d
import span300_report as span
from service272_report import origins,resolve
import release297_report as prev
from cell303_report import evidence
from revision290_report import rows,check,write,cli,window,actions,v

FAMILIES={"ordinary":prev.old.PAIRS[:3],"slow":prev.old.PAIRS[4:]}


def examine(t,j,path):
    evidence_rows=list(v.p.records(path/f"{j}-holes.csv.gz"))
    mode=d.mode(j)
    if mode=="B":
        check(not evidence_rows,"admission active in control")
    else:
        check(all(e["old"]=="0" for e in evidence_rows),"unexpected legacy record")
        t["proof"].append(dict(job=j,**evidence(evidence_rows,mode)))
        remote=[a for a in evidence_rows if 1<=int(a["rx"])<=7 and -1<=int(a["rz"])<=0]
        check(len(remote)==14 and len({(r["rx"],r["rz"]) for r in remote})==14,"scanned regions")
        t["remote"].append(dict(job=j,**evidence(remote,mode)))
        t["holes"].extend(dict(job=j,**r) for r in evidence_rows)
    with patch.object(prev.d,"active",d.gate),patch.object(prev.old.d,"active",d.gate):
        prev.inspect(t,j,path)
    span.spans(t,j,path)
    check(not any(r["extra"] for r in t["pass"] if r["job"]==j),"unexpected continuation")
    events=v.parse(path/f"{j}-visit.csv.gz")
    orders={e["step"]:e["ns"] for e in events if e["event"]=="order"}
    # The outgoing correction probe only covers the first lap. Never infer it from terrain.
    origins_by_id=origins(events)
    vertical=resolve(events)
    positions={p["id"]:p for p in origins_by_id.values()}
    check(len(positions)==len(origins_by_id),"ambiguous position")
    for key,p in origins_by_id.items():
        h=vertical.get(key,{})
        check(not (h and p["fast"]),"two corrections")
        t["correction"].append(dict(job=j,**p,collision=int(bool(h)),y=h.get("y",""),
            requested=h.get("requested",""),wrong=h.get("wrong","")))
    for s in t["span"]:
        if s["job"]!=j:continue
        a,=[r for r in t["action"] if r["job"]==j and r["step"]==s["tick"]-1]
        trace,=[r for r in t["path"] if r["job"]==j and r["step"]==a["step"]]
        check(trace["x"]==a["x"]==s["x"] and trace["use"]==a["use"],"incorrect visit")
        foot,=[r for r in t["foot"] if r["job"]==j and r["x"]==a["x"]]
        p=positions.get(a["number"])
        issued=p["ns"]-orders[a["step"]] if p else -1
        if p:check(issued<=a["packet"] and s["cycle"]==1,"position from future")
        reason="unobserved" if not p else ("collision" if (p["x"],p["id"]) in vertical else
                                          "speed" if p["fast"] else "other")
        t["first"].append(dict(**s,reason=reason,applied=a["apply"],needed=a["ack"],saved=a["saved"],use=a["use"],
            entry=a["packet"],number=a["number"],position=issued,correct=int(bool(p and p["x"]==a["x"])),
            delta=a["ack"]-a["packet"] if a["ack"]>=0 else "",
            status=a["status"],processed=a["handled"],stand=foot["stand_ns"] if s["cycle"]==1 else -1,
            timely=trace["timely"],joint=trace["joint"]))


def partial(path,j):
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    examine(t,j,path)
    print(j,t["bricks"][0],t.get("remote",[]),"get ms",
          sum(r["sync"] for r in t["first"] if r["cycle"]==1)/1e6,flush=True)


def overview(out):
    tables=defaultdict(list)
    data=rows(out/"first.csv")
    for label,pairs in list(FAMILIES.items())+[(j,[(j,)]) for j in d.JOBS]:
        for arm,jobs in enumerate(zip(*pairs)):
            for cycle in (1,2):
                a=[r for r in data if r["job"] in jobs and int(r["cycle"])==cycle]
                check(len(a)==len(jobs)*7,"first count")
                line=dict(group=label,arm=arm,mode=d.mode(jobs[0]),cycle=cycle,n=len(a))
                for k in "work sync parked between gc saved joint timely".split():line[k]=sum(int(r[k]) for r in a)
                for deadline in (250,500):
                    line[f"by{deadline}"]=sum(0<=int(r["use"])<=deadline*1000000 for r in a)
                for k in "sync service_gap full post publication send applied needed use stand".split():
                    values=[int(r[k]) for r in a if int(r[k])>=0]
                    line[k+"_n"]=len(values)
                    for q in (50,95,100):
                        line[k+"_"+str(q)]=prev.old.q(values,q/100)
                tables["overview"].append(line)
    write(tables,out)


def report(root,out):
    prev.old.compare(root,out,d,FAMILIES,["holes.csv.gz"],examine)
    with patch.object(prev.old,"FAMILIES",FAMILIES):prev.paired(out)
    overview(out)


if __name__=="__main__":cli(report)
