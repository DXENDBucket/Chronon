"""Rebuild first-use evidence without network, game processes, desktop or native compilers."""
from pathlib import Path
from collections import Counter
import tempfile

from beyond_objects import ROOT,verify
from beyond_dispatch import rows,total,worlds
from first_use_view import render,DEST
from visit255_report import check
from return308_runs import JOBS

REPORTS=("use306","first307","return308")


def clocks():
    cases=[r for r in rows(306,"race") if r["job"][0] in "012345"]
    check(len(cases)==42 and sum(r["built"]=="0" for r in cases)==13,"historical trials")
    check(all(int(r["gap"])>0 if r["built"]=="0" else int(r["gap"])<0 for r in cases),"send order")
    inputs=rows(306,"input")
    check({(r["job"],r["visit"],r["wanted"]) for r in inputs if r["visit"]!=r["wanted"]}==
        {("4BM","23","15"),("repeat","3","11")},"lost identity example")
    packets=rows(307,"order")
    attempts=rows(307,"action")
    check(len(attempts)==140 and len(packets)==total(rows(307,"bricks"),"attempts"),"attempts")
    check(len(packets)==sum(r["status"]!="missing" for r in attempts),"unreported click")
    for q in packets:
        a,=[r for r in attempts if (r["job"],r["visit"])==(q["job"],q["visit"])]
        check((q["seq"],q["status"],q["required"])==(a["seq"],a["status"],a["number"]),"operation")
        if q["status"] in ("use","awaiting"):
            for key in ("client_delta","post_delta","main_delta"):
                if q[key]:
                    check((int(q[key])<0)==(q["status"]=="use"),"wire order")
    print("307 planned, transmitted, outcomes",len(attempts),len(packets),Counter(a["status"] for a in attempts))


def publication():
    before=rows(307,"publication")
    lifetime=rows(307,"lifetime")
    check(all(r["invisible"]==r["owner"]==r["same"]=="1" and int(r["delay"])>=0 for r in before),"publication")
    check(len(before)==sum(int(r["published"])>=0 for r in lifetime),"producer coverage")
    check(all(r["result"] in ("take","forget") for r in lifetime),"unfinished centre")
    extra=[r for r in rows(307,"pass") if r["extra"]=="1"]
    singles=rows(307,"single")
    check(all(r["player"]=="away" and int(r["job"][0])%2==1 and int(r["sent"])==1<=float(r["credit"])
              and int(r["unacked"])<int(r["cap"]) for r in extra),"ineligible")
    check([(s["job"],s["x"],s["start"]) for s in singles]==[(r["job"],r["x"],r["ns"]) for r in extra],
          "extra coverage")
    check(total(rows(307,"receiver"),"chunks")==len(singles),"single batch")
    check(total(rows(307,"stock")[1:],"physical")==409600,"stock")
    print("307 publications, centres, extra",len(before),Counter(r["result"] for r in lifetime),len(extra))


def feedback():
    counts=[]
    for job in ("8BM","9BM"):
        f=[r for r in rows(307,"feedback") if r["job"]==job and int(r["step"])>=641]
        check([int(r["step"]) for r in f]==list(range(641,769)) and total(f,"extra")==0,"late extra")
        counts.append(sum(int(r["low"])>=2 and r["unacked"]=="0" for r in f))
    check(counts==[8,108] and f[-1]["low"]==f[-1]["high"]=="27","batch counterexample")
    print("307 regular opportunities, no batch outstanding, at least two centres in flight",counts)


def restart():
    entries=rows(308,"restart")
    check({r["job"]:r["trial"] for r in entries}==JOBS and len(entries)==6,"reopen inputs")
    for r in entries:
        b,=[a for a in rows(307,"bricks") if a["job"]==r["trial"]]
        check((b["built"],b["left"])==(r["built"],r["left"]) and
              int(r["after"])+int(r["left"])==15 and r["crossed"]=="2","reopen")
    check(total(rows(308,"stock"),"physical")==6*40960,"cold stock")
    check(len(rows(308,"site"))==42 and len(rows(308,"pacing"))==12,"coverage")
    print("308 built, preserved, now built",total(entries,"built"),total(entries,"left"),total(entries,"after"))


def audit():
    clocks()
    worlds(307,10)
    publication()
    feedback()
    restart()
    for n,expected in ((307,20),(308,12)):
        data=rows(n,"guard")
        check(len(data)==expected==len({(r["job"],r["client"]) for r in data}) and
              all(int(r["grab"])>0 for r in data),"mouse isolation")
        print(n,"protected, grabs, warps",len(data),total(data,"grab"),total(data,"warp"))
    check(render(ROOT/"experiments/307").encode()==DEST.read_bytes(),"stale chart")


if __name__=="__main__":
    base=ROOT/".local"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:verify(Path(tmp),REPORTS,306,{})
    audit()
