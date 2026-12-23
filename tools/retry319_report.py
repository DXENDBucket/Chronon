"""Reconcile same-world #319 arms, their age gates, input opportunities and saved effects."""
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
from statistics import median
import tempfile
import admission318_report as a
from admission318_report import r,check,items,v,write,cli
import retry319_runs as d

PAIRS=[("0BM","1BM"),("2BM","3BM"),("4BM","5BM")]
def recheck(t,j,events):
    orders=items(events,"order")
    actions=[a for a in t["action"]+t["rush"] if a["job"]==j]
    check(len({a["visit"] for a in actions})==len(actions)==28,"visit identity")
    built=[]
    for a in actions:
        cmd=orders[a["visit"]-1]
        check(cmd["step"]==a["step"] and (a["use"]>=0)==bool(a["saved"]),"original use")
        if a["saved"]:built.append(cmd["ns"]+a["use"]-orders[0]["ns"])
    for h in t["fixed"]:
        if h["job"]==j:
            check(sum(0<=n<h["seconds"]*10**9 for n in built)==h["used"],"wall completions")
    # The earlier pipeline labels arm by flush. Keep that evidence and name the trial arm explicitly.
    for key in ("challenge","obstruction","fixed","attempt"):
        for row in t[key]:
            if row["job"]==j:
                check(row["arm"]==1,"batch not flushed")
                row["flush"]=row["arm"]
                row["arm"]=int(j[0])%2

def audit(t,j,path):
    # 'early' in the older tables means a flush, common to both arms in this trial.
    with patch.object(r.prior.d,"early",lambda _:True):
        r.inspect(t,j,path)
    a.queues(t,j,path)
    lap=r.core.read(path/(j+"-lap.csv.gz"))
    events=v.parse(path/f"{j}-visit.csv.gz")
    recheck(t,j,events)
    variant=int(j[0])%2
    covered=[x for x in lap if 2<=x["step"]<=1536]
    # Visit.tick is not yet live at step 1, or after the final tail.
    served=items(events,"retry")
    # Step 769 spans two invocations (Loop index 768 and Quiet turn zero).
    # Pair in observation order, including the duplicate and all three dimensions.
    check(not any(x["gen"] for x in lap if x["step"]==1),"unexpected warmup retry")
    for index,(e,row) in enumerate(zip(served,covered,strict=True)):
        k=e["step"],e["x"]
        check(k==(row["step"],row["world"]),"world or frame")
        check(e["c"]==variant and e["a"]*variant==e["b"] and
              0<=e["a"]<=row["gen"] and not row["cut"],"unexpected fast path")
        t["register"].append(dict(job=j,frame=2+index//3,tick=k[0],world=k[1],failed=row["refused"],
              eligible=e["a"],fast=e["b"],succeeded=row["removed"],loaded_out=row["unload"]))
    check(len(served)==4608,"uncovered retry")

def partial(path,j):
    t=defaultdict(list)
    r.window.visits(t,j,path)
    r.actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    audit(t,j,path)
    for name in ("bricks","service","register"):
        data=t[name]
        if name=="bricks":print(data)
        if name=="service":print("early, no polls, built",sum(e["added_lead"]>0 for e in data),
            sum(e["added_lead"]>0 and e["remaining_polls"]==0 for e in data),sum(e["built"] for e in data))
        if name=="register":print("eligible, fast",sum(e["eligible"] for e in data),sum(e["fast"] for e in data))

def stats(tmp,out):
    def data(name):
        return [dict(x) for x in r.core.rows(tmp/f"{name}.csv")]
    def total(rows,k):return sum(int(a[k]) for a in rows)
    table=defaultdict(list)
    for variant in (0,1):
        jobs=[pair[variant] for pair in PAIRS]
        for key,subset in [("ordinary",jobs),*((j,[j]) for j in jobs)]:
            def pick(k):return [e for e in data(k) if e.get("job") in subset]
            def line(file,**conds):
                x,=[e for e in data(file) if e["study"]==key and int(e["arm"])==variant and
                    all(e[k]==str(w) for k,w in conds.items())]
                return x
            clocks=line("groups",phase=-1)
            tail=line("end")
            echo=line("peers",phase=-1,player="home")
            away=line("peers",phase=-1,player="away")
            fixed=[e for e in pick("fixed") if e["seconds"]=="32"]
            uses=pick("action")+pick("rush")
            eligible=[e for e in pick("service") if int(e["added_lead"])>0]
            challenges=pick("challenge")
            check(len(challenges)==len(subset)*14 and len(uses)==len(subset)*28,"requests")
            check(len(fixed)==len(subset) and total(uses,"saved")==total(pick("bricks"),"built"),"saved")
            work=[e for e in pick("register") if 1<=int(e["tick"])<=768]
            regular=[e for e in pick("action") if e["z"]=="3"]
            completed=[int(e["use"]) for e in regular if e["saved"]=="1"]
            # Independent wall-clock totals were checked against all 28 opportunities in recheck.
            byjob={e["job"]:int(e["used"]) for e in fixed}
            for j in subset:
                remote=[e for e in pick("path") if e["job"]==j]
                check(len(remote)==217 and len([e for e in uses if e["job"]==j])==28,"visit count")
            table["outcome"].append(dict(group=key,variant=variant,n=clocks["n"],
                **{k:clocks[k] for k in ("mean_ms","p50_ms","p95_ms","p99_ms","max_ms","over50","unload","unloading","alloc","cpu","oldest","queue")},
                retries=total(work,"failed"),eligible=total(work,"eligible"),fast=total(work,"fast"),
                home_p99=echo["p99"],away_p99=away["p99"],first=len(completed),
                first_p50=median(completed) if completed else "",quarter=sum(z<=250000000 for z in completed),
                half=sum(z<=500000000 for z in completed),
                first_attempts=len(regular),saved=total(uses,"saved"),single=total(challenges,"completed"),
                entered=total(challenges,"on_server"),added=len(eligible),
                unseen=sum(int(e["remaining_polls"])==0 for e in eligible),
                tested=sum(int(e["refused"])>0 for e in eligible),
                overlap=total(eligible,"overlap"),lead=total(eligible,"added_lead"),
                timely32=total(fixed,"timely"),built32=sum(byjob.values()),visits32=total(fixed,"visits"),
                backlog=tail["stopping"],last=tail["last"],recovery=tail["alloc"],overruns=tail["sustained"],
                recover_unloads=total(pick("after"),"unloaded")))
    write(table,out)

def report(root,out):
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out) as loc:
        tmp=Path(loc)
        a.rebuild(root,tmp,d,audit,families={"ordinary":PAIRS})
        stats(tmp,out)
        for key in ("groups","peers","queue","after","budget","end","rotation","fixed","guard","bricks","stock",
                    "service","tasks","challenge","action","rush","order","foot","register",
                    "blind","obstruction","attempt","path"):
            (out/(key+".csv")).write_bytes((tmp/(key+".csv")).read_bytes())

if __name__=="__main__":cli(report)
