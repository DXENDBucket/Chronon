"""Rebuild each table from the tracked archives. No client, server, desktop or network access."""
from pathlib import Path
from collections import Counter
import csv
import tempfile
from beyond_objects import ROOT,verify
from visit255_report import check
from revision290_report import read
from keep292_report import PAIRS
from walk293_runs import JOBS

REPORTS=("window289","revision290","retain291","keep292","walk293")


def rows(n,name):
    with (ROOT/"experiments"/str(n)/(name+".csv")).open(encoding="ascii") as file:
        return list(csv.DictReader(file))


def total(seq,k):
    return sum(int(v[k]) for v in seq)


def targets():
    # Independent check against the previous stage: never infer a send from FULL publication.
    new=rows(289,"window")
    pairs=rows(287,"stay")
    check(len(new)==len(pairs)==2170,"window count")
    by={(v["job"],v["step"]):v for v in pairs}
    for v in new:
        before=by[v["job"],v["step"]]
        check(all(before[k]==v[k] for k in ("dwell","x","revisit")) and
              before["before"]==v["timely"] and int(before["sim"])==(int(v["sim"])>=0),"visit")
    for r in rows(289,"boundary"):
        if r["series"]=="circuit" and r["phase"]=="5":
            check((r["n"],r["same"],r["already"],r["instant_joint"])==("336","331","327","0"),"same step")


def worlds(n,jobs):
    stock=rows(n,"stock")
    top=[v for v in rows(n,"timing") if v["scene"]==v["part"]=="all" and v["scope"]=="loop"]
    check(len(stock)==len(jobs)+1 and all(v["routes"]=="1024" and v["physical"]=="40960" and v["native"]=="0"
          for v in stock[1:]),"ledger")
    check(len(top)==len(jobs) and all(v["sent"]=="40960" and v["checks"]=="98304" for v in top),"factory")
    windows=rows(n,"window")
    packets=rows(n,"action")
    frames=rows(n,"frame")
    endpoints=rows(n,"bricks")
    check({r["job"] for r in endpoints}==set(jobs),"jobs")
    for summary in endpoints:
        j=summary["job"]
        clicks=[v for v in packets if v["job"]==j]
        trials=[v for v in windows if v["job"]==j]
        check(len(trials)==217 and Counter(v["x"] for v in trials)=={str(i*32):31 for i in range(1,8)},"cadence")
        check(len(clicks)==14 and len({(v["x"],v["z"]) for v in clicks})==14 and
              total(clicks,"saved")==int(summary["built"])==14-int(summary["left"]),"stock")
        for v in clicks:
            if v["status"]=="use":
                check(v["saved"]=="1" and 0<=int(v["ack"])<=int(v["packet"])<=int(v["use"])<=int(v["handled"])
                      and v["server_x"]==v["client_x"],"ordered acceptance")
            else:check(v["saved"]=="0","rejected")
        check(sum(v["job"]==j for v in frames)==int(summary["frames"]),"receiver")
        groups=[v for v in rows(n,"rotation") if v["job"]==j]
        check(len(groups)==13 and total(groups,"issued")==total(groups,"expired")+total(groups,"removed"),"drain")
        pressure,=[v for v in rows(n,"pressure") if v["job"]==j and v["phase"]=="-1"]
        observed,=[v for v in top if v["job"]==j]
        check(pressure["n"]=="768" and abs(int(pressure["work"])-768000*float(observed["mean_us"]))<1 and
              int(pressure["work"])==sum(int(pressure[k]) for k in ("player","unload","outside","engine","rest")),"time")
    print(n,"built, held, applications",total(endpoints,"built"),total(endpoints,"left"),len(frames))


def tags():
    loc=ROOT/"experiments/290/runs"
    samples=[]
    for j in ("0BM","1BM"):
        samples+=read(loc/f"{j}-revisions.csv.gz")
    r=[v for v in samples if v["kind"]==0 and v["bytes"]]
    check(len(r)==186 and all(v["match"]==1 and v["equal"]!=1 for v in r)
          and sum(v["kind"]==3 for v in samples)==10,"storage boundary")
    check(sum(v["equal"]>=0 for v in r)==172 and sum(v["sections"]==1 for v in r)==160,"sections")
    trials=rows(291,"boundary")
    check(len(trials)==42 and [(v["mode"],v["name"],v["reply"],v["disk"]) for v in trials
           if v["reply"]!=v["disk"]]==[("live","foreign","9","10")],"unmediated write")
    print("reads, same complete tag, pending",len(r),sum(v["equal"]==1 for v in r),10)


def paired():
    groups=rows(292,"groups")
    storage=rows(292,"storage")
    def group(study,arm):
        r,=[a for a in groups if a["study"]==study and a["arm"]==str(arm) and a["phase"]=="-1"]
        return r
    for i,(left,right) in enumerate(PAIRS):
        a,b=group(left,0),group(right,0)
        print(left,right,"mean and p99 delta (ms)",*(round(float(b[k])-float(a[k]),3) for k in ("mean_ms","p99_ms")))
    for kind,pairs in (("closed",PAIRS[:3]),("original",PAIRS[3:])):
        for arm in (0,1):
            jobs={p[arm] for p in pairs}
            age=[r for r in storage if r["job"] in jobs and 0<=int(r["phase"])<6]
            numbers=group(kind,arm)
            check(int(numbers["n"])==len(jobs)*768 and all(int(numbers["store_"+k])==total(age,k)
              for k in ("hits","reads","miss","prepare","copy","writes","retained")),"storage accounting")
            print(kind,arm,"mean, hits, reads, cost ms",round(float(numbers["mean_ms"]),3),
                  numbers["store_hits"],numbers["store_reads"],round(sum(total(age,k) for k in ("miss","prepare","copy"))/1e6,2))
    check(group("shadow",0)["store_hits"]=="1438" and total(storage,"mismatch")==0,"shadow")


def reopen():
    records=rows(293,"restart")
    check(len(records)==4 and {v["trial"] for v in records}==set(JOBS.values()),"selection")
    for v in records:
        early,=[r for r in rows(292,"bricks") if r["job"]==v["trial"]]
        check(v["built"]==early["built"] and v["left"]==early["left"] and
              v["crossed"]=="2" and int(v["after"])+int(v["left"])==15,"walk and rebuild")
    print("cold sites, walking builds, inventory",len(rows(293,"site")),len(records),total(records,"left"))
    for n,count in ((290,4),(292,18),(293,8)):
        guard=rows(n,"guard")
        check(len(guard)==count==len({(v["job"],v["client"]) for v in guard})
              and all(int(v["grab"])>0 for v in guard),"cursor")
        print(n,count,"clients, suppressed grab/warp",total(guard,"grab"),total(guard,"warp"))


if __name__=="__main__":
    local=ROOT/".local"
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=local) as tmp:verify(Path(tmp),REPORTS,289,{})
    targets()
    worlds(290,["0BM","1BM"])
    tags()
    worlds(292,[f"{i}BM" for i in range(9)])
    paired()
    reopen()
