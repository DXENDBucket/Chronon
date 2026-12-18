"""Separate the first overloaded second from sustained debt and outstanding world writes."""
import capacity156_runs as d
from delivery_chart import overlap
import series150_report as paired
from stream154_report import cli,write,extra,driver,history,prior,patch,wide,check


def window(rows):
    debt=streak=peak=recovery=0
    for r in rows:
        debt=max(0,debt+r["wall_ns"]-wide.BUDGET)
        streak=streak+1 if debt else 0
        peak=max(peak,debt)
        recovery=max(recovery,streak)
    return peak,debt,recovery


def report(root,out):
    with d.rectangle(),patch.object(paired,"pairs",lambda _:[]),patch.object(d.batch,"annotate",d.annotate):
        exp=driver(d)
        result=extra(root,exp,True)
        for name in ("pairs","matched","pooled"):
            del result[name]
        growth=[]
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(exp)):
            pauses=list(history.clocks(clock,gc))
            wide.overlay(rows,enc,pauses)
            worst=next(v for v in result["busiest"] if v["job"]==j)
            cuts=[overlap(e["begin_ns"],e["end_ns"],pauses) for e in enc
                  if e["inside"] and worst["first"]<=e["step"]<=worst["last"]]
            check(len(cuts)==worst["encodes"],"window")
            worst.update(encoding_pause_min_ms=sum(lo for lo,_ in cuts)/1e6,
                         encoding_pause_max_ms=sum(hi for _,hi in cuts)/1e6)
            seq=rows[121:1001]
            check(all(sum(r["made"] for r in seq[i:i+8])==c[0] for i in range(0,880,8)),"period")
            peak,lag,recovery=window(seq)
            work=sum(r["made"] for r in seq)
            span=rows[1001]["begin_ns"]-seq[0]["begin_ns"]
            cap=next(r for r in result["capacity"] if r["job"]==j)
            check((peak/1e6,lag/1e6,work)==(cap["peak_lag_ms"],cap["end_lag_ms"],cap["completed"]),"budget")
            growth.append(dict(job=j,lines=c[0],chunks=d.CHUNKS,layers=c[0]//d.PLANE,
                completed=work,span_ms=span/1e6,per_sec=round(work*1e9/span,1),
                longest_positive_debt_ticks=recovery,
                late_without_encode=sum(r["wall_ns"]>wide.BUDGET and not r["encodes"] for r in seq),
                target_peak=max(r["target_issued"]-r["target_done"] for r in rows),
                target_completed=rows[-1]["target_done"],pressure=max(max(t["qin"],t["qout"]) for t in seq)))
    write(dict(**result,growth=growth),out)


if __name__=="__main__":
    cli(report)
