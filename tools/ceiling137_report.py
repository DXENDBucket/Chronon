"""Check fixed-time service capacity for both real execution paths, including the refill and drain."""
import ceiling137_runs as d
import cargo133_report as cargo
from cargo133_report import history,prior,check,write,cli
from off92_report import BUDGET


def debt(rows):
    lag=streak=longest=0
    for i in range(0,len(rows),20):
        window=rows[i:i+20]
        check(len(window)==20,"20 tick window")
        for r in window:
            lag=max(0,lag+r["wall_ns"]-BUDGET)
        over=sum(t["wall_ns"] for t in window)>20*BUDGET
        streak=streak+1 if over else 0
        longest=max(streak,longest)
    return longest,lag


def pressure(sample,stop):
    # Fixed phase 20-tick windows can alias bursts. Also check *every* alignment of a full second.
    rows=[*sample,stop]
    rolling=sum(r["wall_ns"] for r in sample[:20])
    worst=span=peak=lag=0
    for i,r in enumerate(sample):
        lag=max(0,lag+r["wall_ns"]-BUDGET)
        peak=max(lag,peak)
        if i<19:
            continue
        if i>=20:
            rolling+=r["wall_ns"]-sample[i-20]["wall_ns"]
        worst=max(worst,rolling)
        span=max(span,rows[i+1]["begin_ns"]-rows[i-19]["begin_ns"])
    check(0<worst<=span,"rolling window")
    return dict(max_work_20_ms=worst/1e6,max_span_20_ms=span/1e6,peak_lag_ms=peak/1e6)


def report(root,out):
    result=prior.tables(root,d)
    capacity=[]
    for j,c,rows,clock,enc,gc,setup in history.read(root,prior.driver(d)):
        if j.endswith("C"):
            cargo.verify(rows,c,"C")
        else:
            check(all(r["cycled"]==0 for r in rows),"stack path")
        sample=rows[121:1001]
        check(len(rows)==1033 and len(sample)==880,"window size")
        for i in range(0,len(sample),8):
            check(sum(r["made"] for r in sample[i:i+8])==c[0],"completed cycle")
        count=sum(r["made"] for r in sample)
        span=rows[1001]["begin_ns"]-rows[121]["begin_ns"]
        streak,lag=debt(sample)
        stop=rows[-1]
        check(stop["issued"]==stop["completed"] and stop["pending"]==0,"unfinished")
        capacity.append(dict(job=j,n=c[0],ticks=len(sample),completed=count,span_ms=round(span/1e6,3),
            per_sec=round(count*1e9/span,1),max_consecutive_overloaded_20=streak,formal_lag_ms=lag/1e6,
            pressure=max(r["qout"] for r in sample),refill_us=rows[512]["wall_ns"]/1000,
            issued=stop["issued"],done=stop["completed"],pending=stop["pending"],**pressure(sample,rows[1001])))
    write(dict(**result,capacity=capacity),out)


if __name__=="__main__":
    cli(report)
