"""Audit real dispatch, back pressure, echoes and edits using sender credit and queue histories."""
from collections import defaultdict
from pathlib import Path
import math
import resume296_runs as d
import dispatch295_report as old
from revision290_report import actions,window,read,rows,rebuild,prev,write,cli,check,v

PAIRS=[(str(i)+"BM",str(i+1)+"BM") for i in range(0,10,2)]
FAMILIES={"closed":PAIRS[:3],"original":PAIRS[3:4],"slow":PAIRS[4:]}


def q(values,p):
    return sorted(values)[math.ceil(p*len(values))-1] if values else -1


def audit(tables,j,path):
    old.inspect(tables,j,path,d.active(j))
    events=v.parse(path/f"{j}-visit.csv.gz")
    for who,which in enumerate(("home","away")):
        sent=[a for a in events if a["event"]=="ping" and a["x"]==who]
        back=[a for a in events if a["event"]=="pong" and a["x"]==who]
        check([a["step"] for a in sent]==list(range(8,769,8)) and
              [a["a"] for a in back]==[a["a"] for a in sent],"missing ping")
        for a,b in zip(sent,back):
            check(b["ns"]>=a["ns"],"early reply")
            tables["echo"].append(dict(job=j,player=which,step=a["step"],reply=b["step"],
                                        ns=b["ns"]-a["ns"],token=a["a"]))
    frames=read(path/f"{j}-receive.csv.gz")
    lag=read(path/f"{j}-lag.csv.gz")
    remote=[a for a in frames if a["x"]]
    check([a["x"] for a in lag]==([a["x"] for a in remote[14:]] if d.slow(j) else []),"drain order")
    check(all(a["end"]-a["start"]>=75000000 for a in lag),"consumer")
    controls=[e for e in events if e["event"]=="order"]
    end=controls[-1]["epoch"]
    final=events[-1]["epoch"]
    check(not remote or remote[-1]["epoch"]<=final,"missed recovery")
    paths=[r for r in tables["path"] if r["job"]==j]
    passes=[r for r in tables["pass"] if r["job"]==j and r["extra"]]
    offered=[r for r in paths if r["why"]==0]
    if d.active(j):
        check(passes and len(passes)==len(offered),"continuation lost")
        for p,a in zip(passes,offered):
            check(p["x"]==a["x"] and bool(p["sent"])==(a["extra"]==1) and
                  (p["sent"] or p["queue"]==p["after"] and p["credit"]==p["remainder"]),"lost wake")
    else:check(not passes,"unexpected activation")
    tables["receiver"].append(dict(job=j,lagged=len(lag),sleep=sum(a["end"]-a["start"] for a in lag),
        n=len(remote),rejected=sum(not a["accepted"] for a in remote),
        late=sum(a["epoch"]>=end for a in remote),spill=max(0,remote[-1]["epoch"]-end),
        offered=len(offered),resumed=len(passes),empty=sum(not r["sent"] for r in passes),chunks=sum(r["sent"] for r in passes),
        peak=max((r["sent"] for r in passes),default=0)))


def partial(path,j):
    # Do not give the next arm a green light on timing evidence alone.
    t=defaultdict(list)
    window.visits(t,j,path)
    actions(t,j,path,v.parse(path/f"{j}-visit.csv.gz"))
    audit(t,j,path)
    print(j,t["receiver"][0],t["bricks"][0])

def combined(tables,out,root,study,arm,jobs):
    def take(name):
        return [a for a in rows(out/(name+".csv")) if a["job"] in jobs]
    def total(batch,k):return sum(int(a[k]) for a in batch)
    def peak(batch,k):return max(int(a[k]) for a in batch)
    def times(batch,k):return [int(a[k]) for a in batch if int(a[k])>=0]
    def latency(batch,k):
        data=times(batch,k)
        return {k+"_count":len(data),k+"_p50":q(data,.5),k+"_p95":q(data,.95),k+"_max":max(data,default=-1)}
    slot,echo,queue,uses,receiver,pressure,after,drain,foot,budget=map(take,(
        "path","echo","queue","action","receiver","pressure","after","clear","foot","budget"))
    clocks=take("clock")
    check(len(slot)==217*len(jobs) and len(uses)==14*len(jobs),"cross-server scale")
    schedule=[]
    for j in jobs:
        def fetch(k):return read(root/"runs"/(j+"-"+k+".csv.gz"))
        schedule+=prev.prior.split(fetch("loop"),fetch("cover"))
        senders=[a for a in queue if a["job"]==j and a["phase"]=="-1"]
        measured,=[a for a in pressure if a["job"]==j and a["phase"]=="-1"]
        check(len(senders)==2 and total(senders,"sent")==int(measured["sent"]),"load cross-check")
    label=dict(study=study,arm=arm)
    for phase in [-1,*range(6)]:
        batch=[a for i,a in enumerate(schedule) if phase==-1 or (i%768)//128==phase]
        data=[a for a in slot if phase==-1 or int(a["phase"])==phase]
        line=[a for a in queue if int(a["phase"])==phase and a["player"]=="away"]
        tables["groups"].append(dict(**label,phase=phase,**prev.metrics(batch),
            visits=len(data),added=len(times(data,"added")),delivered=len(times(data,"send")),
            sim=len(times(data,"sim")),timely=total(data,"timely"),joint=total(data,"joint"),
            safe=sum(int(a["joint"]) and int(a["exit"])-int(a["apply"])>5000000 for a in data),
            headstart=sum(int(a["why"])==0 for a in data),
            advance=sum(int(a["extra"])==1 for a in data),
            cancelled=total(line,"lost"),neighbours=total(line,"neighbours"),block=total(line,"blocked"),
            queue=peak(line,"peak"),oldest=peak(line,"longest"),abandoned=peak(line,"cancel_age"),
            **latency(data,"apply")))
        for player in ("home","away"):
            echoes=[a for a in echo if a["player"]==player and (phase==-1 or (int(a["step"])-1)//128==phase)]
            regular=[a for a in queue if int(a["phase"])==phase and a["player"]==player]
            check(len(echoes)==len(jobs)*(96 if phase==-1 else 16),"echo denominator")
            tables["peers"].append(dict(**label,phase=phase,player=player,**latency(echoes,"ns"),
                p99=q(times(echoes,"ns"),.99),gap=peak(regular,"gap"),sent=total(regular,"sent"),exceed=sum(t>50000000 for t in times(echoes,"ns"))))
    for dwell,gap in ((1,4),(1,8),(2,8),(2,16),(16,128)):
        part=[a for a in slot if int(a["dwell"])==dwell and int(a["gap"])==gap]
        tables["contrast"].append(dict(**label,dwell=dwell,gap=gap,n=len(part),
            track=len(times(part,"tracked")),marked=len(times(part,"added")),eligible=sum(int(a["why"])==0 for a in part),
            extra=sum(int(a["extra"])==1 for a in part),timely=total(part,"timely"),joint=total(part,"joint"),
            sim=len(times(part,"sim")),**latency(part,"tracked"),**latency(part,"wait")))
    for z in ("3","4"):
        attempts=[a for a in uses if a["z"]==z]
        places=[a for a in slot if a["phase"]==str(int(z)-2)]
        tables["build"].append(dict(**label,cycle=int(z)-2,n=len(attempts),built=total(attempts,"saved"),
            waiting=sum(a["status"]=="awaiting" for a in attempts),
            late=sum(int(a["packet"])>=int(a["exit"]) for a in attempts),
            **{f"by{k}":sum(0<=int(a["use"])<=k*1000000 for a in attempts) for k in (250,500,1000)},
            **latency(places,"send"),**latency(attempts,"apply"),**latency(attempts,"use"),
            **latency(attempts,"handled"),**latency(places,"opportunity")))
    tables["landing"].append(dict(**label,affected=sum(int(a["falls"])>0 for a in foot),
        falls=total(foot,"falls"),positions=total(foot,"positions"),**latency(foot,"stand_ns")))
    stats=[a for a in take("timing") if a["scope"]=="loop" and a["scene"]==a["part"]=="all"]
    empty=[a for a in drain if a["metric"]=="open"]
    tables["end"].append(dict(**label,**{k:total(receiver,k) for k in ("lagged","sleep","n","rejected","late","offered","resumed","empty","chunks")},
        spill=peak(receiver,"spill"),alloc=total(after,"alloc"),last=peak([a for a in drain if a["metric"]=="unload"],"last"),
        stopping=total(empty,"at_stop"),peak=peak(empty,"maximum"),sustained=total(budget,"sustained"),
        wall_range=peak(clocks,"wall_range"),peak_mib=max(float(a["peak_MiB"]) for a in stats)))


def compare(root,out,runner,families,extra=(),inspect=audit):
    rebuild(root,out,runner,["contact.csv.gz","lag.csv.gz",*extra],runner.gate,inspect)
    tables=defaultdict(list)
    for key,pairs in families.items():
        for arm in (0,1):combined(tables,out,root,key,arm,[p[arm] for p in pairs])
    for j in runner.JOBS:combined(tables,out,root,j,int(d.active(j)),[j])
    write(tables,out)


def report(root,out):
    from unittest.mock import patch
    with patch.object(d,"JOBS",["0BM","1BM"]):
        compare(root,out,d,{"pilot":PAIRS[:1]})


if __name__=="__main__":cli(report)
