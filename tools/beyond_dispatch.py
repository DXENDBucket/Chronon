"""Recompute dispatch experiments from archived observations only. No client or server launch."""
from pathlib import Path
import csv
from collections import Counter
import tempfile

from beyond_objects import ROOT,verify
from visit255_report import check
from dispatch_view import render,DEST
from walk293_runs import JOBS

REPORTS=("slot294","dispatch295","resume296","release297","rejoin298","edits299")


def rows(n,name):
    with (ROOT/f"experiments/{n}/{name}.csv").open(encoding="ascii") as file:
        return list(csv.DictReader(file))


def total(data,k):
    return sum(int(r[k]) for r in data)


def worlds(n,jobs,extra=(),supply=14):
    clicks=rows(n,"action")+list(extra)
    blocks=rows(n,"bricks")
    frames=rows(n,"frame")
    inventory=rows(n,"stock")
    summaries=rows(n,"timing")
    arrivals=rows(n,"path")
    check(len(blocks)==jobs and len(inventory)==jobs+1,"jobs")
    for v in blocks:
        job=v["job"]
        stock,=[r for r in inventory if r["job"]==job]
        loop,=[r for r in summaries if r["job"]==job and r["scene"]==r["part"]=="all" and r["scope"]=="loop"]
        check((loop["n"],loop["sent"],loop["checks"])==("768","40960","98304") and
              (stock["routes"],stock["physical"],stock["native"])==("1024","40960","0"),"factory")
        attempts=[r for r in clicks if r["job"]==job]
        check(len(attempts)==supply and len({(r["x"],r["z"]) for r in attempts})==supply and
              total(attempts,"saved")==int(v["built"])==supply-int(v["left"]),"build totals")
        check(sum(r["job"]==job for r in frames)==int(v["frames"]),"frame count")
        positions=[r for r in arrivals if r["job"]==job]
        check(len(positions)==217 and Counter(r["x"] for r in positions)=={str(i*32):31 for i in range(1,8)},"route")
        for a in attempts:
            match,=[r for r in positions if r["step"]==a["step"]]
            check(match["x"]==a["x"] and match["action"]==a["status"] and match["use"]==a["use"],"attempt")
            if a["saved"]=="1":
                check(0<=int(a["ack"])<=int(a["packet"])<=int(a["use"])<=int(a["handled"]) and
                      a["client_x"]==a["server_x"] and a["status"]=="use","illegitimate interaction")
        for r in positions:
            if int(r["send"])>=0:
                check(min(int(r[k]) for k in ("tracked","added","first"))>=0 and
                      max(int(r[k]) for k in ("tracked","added","first"))<=int(r["send"]),"early terrain")
            if r["extra"]=="1":
                check(r["why"]=="0" and float(r["credit"])>=1 and
                      int(r["added"])<=int(r["opportunity"])<=int(r["first"]),"unearned credit")
    print(n,"worlds, builds, left, applied",jobs,total(blocks,"built"),total(blocks,"left"),len(frames))


def published(n):
    before=rows(n,"publication")
    records=rows(n,"lifetime")
    check(all(r["invisible"]==r["owner"]==r["same"]=="1" and int(r["delay"])>=0 for r in before),"publication")
    check(len(before)==sum(int(r["published"])>=0 for r in records),"matched producer")
    check(all(r["result"] in ("take","forget") for r in records),"unfinished centre")
    resumed=[r for r in rows(n,"pass") if r["extra"]=="1"]
    check(all(r["player"]=="away" and 0<int(r["sent"])<=float(r["credit"]) and
              int(r["unacked"])<int(r["cap"]) for r in resumed),"bad batch")
    check(len(resumed)==sum(r["extra"]=="1" for r in rows(n,"path")),"missing centre")
    print(n,"published, admission outcomes, continuations",len(before),Counter((r["not_current"],r["result"]) for r in records),len(resumed))


def restart():
    trials=rows(298,"restart")
    check(len(trials)==4 and {r["trial"] for r in trials}==set(JOBS.values()),"world selection")
    for r in trials:
        a,=[v for v in rows(297,"bricks") if v["job"]==r["trial"]]
        check(a["built"]==r["built"] and a["left"]==r["left"] and
              int(r["after"])+int(r["left"])==15 and r["crossed"]=="2","reopen")
    print("old builds, preserved player bricks, new total",total(trials,"built"),total(trials,"left"),total(trials,"after"))


def cross_check():
    check(len(rows(294,"slot"))==1953,"prior")
    for n,count in ((295,2),(296,2),(297,10),(299,2)):worlds(n,count)
    first=[r for r in rows(296,"pass") if r["extra"]=="1"]
    check(len(first)==43 and sum(r["sent"]=="0" for r in first)==32,"lost counterexample")
    for n in (297,299):published(n)
    restart()
    changes=rows(299,"edits")
    check(len(changes)==14 and all(int(r["later"])>0 for r in changes),"missing edit")
    print("old state applied >5 ms past edit",sum(int(r["application_after"])>5000000 for r in changes))
    for n,clients in ((295,4),(296,4),(297,20),(298,8),(299,4)):
        data=rows(n,"guard")
        check(len(data)==clients==len({(r["job"],r["client"]) for r in data}) and
              all(int(r["grab"])>0 for r in data),"pointer")
        print(n,clients,"protected, blocked grabs/warps",total(data,"grab"),total(data,"warp"))
    check(render(ROOT/"experiments/297").encode()==DEST.read_bytes(),"stale chart")


if __name__=="__main__":
    base=ROOT/".local"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as temp:verify(Path(temp),REPORTS,294,{})
    cross_check()
