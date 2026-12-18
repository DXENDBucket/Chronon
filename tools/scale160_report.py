"""Measure the cost of each burst and the sustained backlog separately at every scale."""
import scale160_runs as d
from blast158_report import tables,write,cli,check,overlap,prev


def detail(out,j,c,rows,seq,enc,pauses):
    b=out["busiest"][-1]
    clips=[overlap(e["begin_ns"],e["end_ns"],pauses) for e in enc
           if e["inside"] and b["first"]<=e["step"]<=b["last"]]
    check(len(clips)==b["encodes"],"peak window")
    b.update(pause_lo=sum(x for x,_ in clips)/1e6,pause_hi=sum(y for _,y in clips)/1e6)
    out["supply"].append(dict(job=j,depletion_ms=rows[504]["wall_ns"]/1e6,
        refill_ms=rows[512]["wall_ns"]/1e6,outstanding=max(x["target_issued"]-x["target_done"] for x in rows),
        target_completed=rows[-1]["target_done"]))
    for name,part in (("without_encoding",[v for v in seq if v["made"] and not v["encodes"]]),
                      ("steady",[v for v in seq if v["made"] and not v["encodes"] and not v["possible"]
                                 and v["step"]%512 not in (0,504)])):
        if part: out["deliveries"].append(dict(job=j,scope=name,**prev.stats(part)))


def report(root,out):
    with d.old.rectangle():
        result=tables(root,d,detail,False)
    write(result,out)


if __name__=="__main__":
    cli(report)
