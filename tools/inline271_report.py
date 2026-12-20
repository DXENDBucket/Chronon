"""Verify #245 dispatch, including the normal priority order, and identify repeated teleports."""
from collections import defaultdict
from struct import pack,unpack
import dispatch245_report as queue
import inline271_runs as d
import repeat270_report as prior
from repeat270_report import check,prev,cli


def xcoord(bits):
    return unpack(">d",pack(">q",bits))[0]


def origins(events):
    current=None
    positions={}
    for e in events:
        if e["event"]=="fast":
            check(current is None,"overlapping corrections")
            current=e
        if e["event"]!="position":continue
        key=e["x"],e["a"]
        check(key not in positions,"duplicate teleport")
        actual=xcoord(e["b"])
        start=xcoord(e["c"])
        if current:
            check(current["x"]==e["x"] and current["step"]==e["step"] and
                  xcoord(current["b"])==actual and xcoord(current["c"])==start,"moved target")
        positions[key]=dict(x=e["x"],id=e["a"],step=e["step"],ns=e["ns"],target=actual,base=start,
            fast=int(current is not None),incoming=xcoord(current["a"]) if current else "")
        current=None
    check(current is None and positions,"incomplete correction")
    return positions


def corrections(tables,j,events):
    ids=origins(events)
    for p in ids.values():tables["positions"].append(dict(job=j,**p))
    for q in tables["confirm"]:
        if q["job"]!=j:continue
        x=q["x"]
        first=next(e for e in events if e["event"]=="order" and e["x"]==x)
        own=ids[x,q["teleport"]] if q["packet"]>=0 else None
        if own:
            check(first["ns"]<=own["ns"]<=first["ns"]+q["packet"] and own["target"]==x*16+10.5,
                  "wrong teleport")
        tables["gate"].append(dict(job=j,x=x,status=q["status"],before=q["before"],id=q["teleport"],
            correction=own["fast"] if own else -1,base=own["base"] if own else "",
            incoming=own["incoming"] if own else "",target=own["target"] if own else "",
            position=own["ns"]-first["ns"] if own else -1,packet=q["packet"],ack=q["matched"],
            saved=q["saved"]))


def progress(tables,j,path):
    jobs,times,batches=queue.raw(path,j)
    check(len(jobs)>0 and batches,"no messages")
    for s,e in [(1,128),(129,256),(257,384),(385,512),(513,640),(641,768),(769,1536),(1537,1537)]:
        now=[v for v in jobs.values() if s<=v["posted"]<=e]
        end=[v for v in jobs.values() if v["posted"]<=e<v["answered"]]
        started=[v for v in jobs.values() if s<=v["called"]<=e]
        backlog=[v for v in end if v["added"]<=e<v["chosen"]]
        ss=[b for b in batches if s<=b["t"]<=e]
        check(len(end)==sum(v["posted"]<=e for v in jobs.values())-sum(v["answered"]<=e for v in jobs.values()),
              "outstanding message count")
        tables["service"].append(dict(job=j,start=s,stop=e,posted=len(now),ran=len(started),
            answered=sum(s<=v["answered"]<=e for v in jobs.values()),outstanding=len(end),
            queued=len(backlog),unselected_full=sum(v["kind"]==0 for v in backlog),
            oldest=max((e-v["posted"] for v in end),default=-1),same=sum(v["called"]==v["posted"] for v in now),
            batches=len(ss),delayed=sum(v["called"]>v["chosen"] for v in started),
            max_ns=max((v["ack"]-v["origin"] for v in now),default=0)))
    formal=[v for v in jobs.values() if 1<=v["posted"]<=768]
    check(formal,"no formal jobs")
    tables["drain"].append(dict(job=j,total=len(jobs),batches=len(batches),formal=len(formal),
        last=max(v["answered"] for v in formal),late=sum(v["answered"]>768 for v in formal),
        late_full=sum(v["answered"]>768 and not v["kind"] for v in formal),
        shutdown=sum(v["answered"]>1536 for v in formal)))


def validate(tables,j,path,result,detailed=True):
    prior.audit(tables,j,path,result)
    row,=prev.read(path/f"{j}-inline.csv.gz")
    active=int(j[0])%2
    check(row["active"]==active and row["maps"]==3 and row["failed"]==row["nested"]==0,"unsafe executor")
    check(0<=row["creator"]<=row["runs"] and 0<=row["chains"]<=row["runs"] and
          all(bool(row[k])==bool(active) for k in ("creator","creator_ns","runs","longest","chains")),
          "missing inline evidence")
    tables["executor"].append(dict(job=j,**row))
    corrections(tables,j,prev.parse(path/f"{j}-visit.csv.gz"))
    if detailed:progress(tables,j,path)


def rebuild(root,out,module,number,pairs,detailed):
    def audit(tables,j,path,result):
        validate(tables,j,path,result,detailed)
    extras=list(prior.extras(module.JOBS))
    for j in module.JOBS:
        extras.append(j+"-inline.csv.gz")
        if detailed:extras.append(j+"-dispatch.csv.gz")
    prev.report(root,out,module,lambda _:[],extras,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,number,{j:root/"runs" for j in module.JOBS},pairs)
    prev.write(tables,out)


def report(root,out):
    rebuild(root,out,d,271,[tuple(d.JOBS)],True)


if __name__=="__main__":cli(report)
