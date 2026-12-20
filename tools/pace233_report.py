"""Verify the exact ramp, all paid work and the distinction between issued commands and host outcomes."""
from collections import defaultdict
import math
import pace233_runs as d
import cover219_report as r
from cover219_report import read,cli,check,write


def validate(data,islands):
    targets=[]
    check(len(data)==768,"length")
    for n,t in enumerate(data):
        period=32>>(n//128)
        active=n>=128 and n%period==0
        check(t["step"]==n+1 and t["ns"]>=0 and bool(t["ns"])==active,"command gate")
        if active:
            number=len(targets)+1
            x=(2 if number%2 else 10) if islands==1 else 10+512*(number%islands)
            targets.append((x+0.5,3.5))
        else: x=0
        check(t["x"]==x,"destination")
    check(len(targets)==248,"moves")
    return targets


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    r.metadata(path,r.names(d.JOBS)+[j+"-pace233.csv.gz" for j in d.JOBS],d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        commands=read(path/(j+"-pace233.csv.gz"))
        targets=validate(commands,d.ISLANDS[j[1]])
        result=r.one(path,j,second_positions=targets)
        r.summarize(tables,j,result,default_space=False)
        _,loop,_,_,obs=result
        for w in range(6):
            sl=slice(w*128,(w+1)*128)
            periods=loop[sl]
            durations=[(x["span"]-x["idle"]-x["yield_ns"])/1000 for x in periods]
            debt=peak=0
            for dt in durations:
                debt=max(0,debt+dt-50000)
                peak=max(debt,peak)
            durations.sort()
            signals=commands[sl]
            check(all(t["ns"]<=p["body"] for t,p in zip(signals,periods,strict=True)),"command clock")
            cap=tables["capacity"][-6+w]
            tables["ramp"].append(dict(job=j,stage=w,period=32>>w if w else 0,
                commands=sum(bool(s["ns"]) for s in signals),command_us=sum(s["ns"] for s in signals)/128000,
                mean_us=sum(durations)/128,max_us=max(durations),over50=sum(x>50000 for x in durations),
                groups_over=cap["exceeded"],sustained=cap["sustained"],
                **{"p"+str(q):durations[math.ceil(q*1.28)-1] for q in (50,95,99)},
                **{k:sum(x[k] for x in obs[sl]) for k in
                    ("promoted","ready","sent","dropped","submitted","unloading","simulated","draws","shifts")},
                **{k+"_min":min(x[k] for x in obs[sl]) for k in ("ticking","simulated","holders")},
                **{k+"_max":max(x[k] for x in obs[sl]) for k in ("ticking","simulated","holders")},
                extra_ticks=sum(x["simulated"]>163 for x in obs[sl]),
                peak_debt_ms=peak/1000,end_debt_ms=debt/1000,
                **{k:sum(x[k] for x in periods) for k in ("cycles","alloc","byte_out","task_matched","queued")},
                **{k:sum(x[k+"_ns"] for x in periods)/128000 for k in ("task","unload","chunks")},
                end_holders=obs[sl][-1]["holders"],end_ticking=obs[sl][-1]["ticking"]))
    write(tables,out)


if __name__=="__main__":
    cli(report)
