"""Rebuild all 318–320 outputs, then test the cross-run conclusions separately."""
from collections import Counter
import json
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify
from admission_view import check_page
from beyond_dispatch import rows,total
from beyond_feedback import guards
from visit255_report import check

def check_arrivals(services,blind):
    seen={(r["job"],r["visit"],r["task"]):r for r in blind if r["kind"]=="2"}
    early=[r for r in services if int(r["added_lead"])>0]
    for r in early:
        key=r["job"],r["visit"],r["task"]
        check(key in seen,"task was not in this visit")
        witness=seen[key]
        check(witness["value"]==r["use"] and witness["lead"]==r["added_lead"] and
            int(witness["residual"])==int(witness["lead"])-int(witness["full_unload"])<=0,
            "compression model")
        check(int(r["arrival_lead"])>=int(r["added_lead"])>=int(r["overlap"])>=0 and
            int(r["ack_lead"])>0 and r["ack_first"]=="1" and r["status"]=="reach" and
            int(r["head_after"])>0 and r["remaining_polls"]==r["refused"]==r["built"]=="0",
            "input order")
    return len(early)

def audit():
    def meta(n):
        return json.loads((ROOT/f"experiments/{n}/runs/manifest.json").read_bytes())
    a,b=meta(318),meta(319)
    check(all(a[k]==b[k] for k in ("rebuilt_seed_sha256","snapshot","flags","java","cpu","os")),
          "not the same rebuilt world")
    check(len(rows(318,"history"))==23,"old sample")
    for n,jobs,count,early in ((318,1,1111,8),(319,6,7266,32),(320,2,454,0)):
        guards(n,2*jobs)
        stock=[x for x in rows(n,"stock") if x["job"]!="seedGI"]
        check(len(stock)==jobs and all(x["physical"]==x["paid"]=="40960" and
            x["native"]=="0" and x["routes"]=="1024" for x in stock),"conservation")
        tasks=rows(n,"tasks")
        check(len(tasks)==len({(x["job"],x["id"]) for x in tasks})==count,"task coverage")
        if n==320:continue
        check(len(rows(n,"bricks"))==jobs and all(r["built"]==r["left"]=="14"
              for r in rows(n,"bricks")),"two laps")
        service=rows(n,"service")
        check(len(service)==14*jobs and check_arrivals(service,rows(n,"blind"))==early and
              total(rows(n,"challenge"),"on_server")==early,"arrivals")
        check(all(r["status"]=="reach" and r["completed"]==r["saved"]=="0"
                  for r in rows(n,"challenge")),"single tick")
        print(n,count,"tasks,",early,"early clicks, none checked before departure")
    frame=rows(319,"register")
    check(len(frame)==6*4608 and all(x["eligible"]==x["failed"] and
          int(x["fast"])==int(x["job"][0])%2*int(x["eligible"]) for x in frame),"path coverage")
    check(Counter(r["job"] for r in rows(319,"obstruction"))==dict.fromkeys(("0BM","2BM","3BM","4BM"),8),
          "early cohorts")
    groups=[r for r in rows(319,"outcome") if r["group"]=="ordinary"]
    check(len(groups)==2 and all(r["saved"]==r["built32"]=="42" and r["n"]=="2304"
              and r["first"]=="21" and r["single"]=="0" for r in groups),"outcome")
    check([int(r["added"]) for r in groups]==[24,8],"early count")
    tail={r["job"]:int(r["refused"]) for r in rows(319,"rotation") if r["phase"]=="5"}
    check(tail["3BM"]>tail["2BM"]>0 and tail["1BM"]==tail["5BM"]==0,"contrary pair")
    for r in rows(320,"restart"):
        check(r["built"]==r["left"]=="14" and r["after"]=="15" and r["crossed"]=="2","walk")
    clicks=rows(320,"click")
    check(len(clicks)==2 and {r["add_phase"] for r in clicks}=={"tick","wait"} and all(
        r["handler_phase"]=="wait" and int(r["wait"])<=int(r["delivery"])<=int(r["waitEnd"])
        and int(r["movements"])>0 for r in clicks),"walk service")
    print("320 454 tasks, two walk clicks served during wait, both saved")

if __name__=="__main__":
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
        verify(Path(tmp),("admission318","retry319","walk320"),318,{})
    audit()
    check_page()
