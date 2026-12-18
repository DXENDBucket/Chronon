"""Charge the input loop and both subregions of block entity simulation to the complete turn."""
from collections import defaultdict
from statistics import median
import mutate166_runs as d
from scale160_report import tables,write,cli,check,prev,detail


def boundary(j,t):
    row=dict(job=j,step=t["step"],ms=t["wall_ns"]/1e6,blocks_ms=t["blocks_ns"]/1e6,
        input_ms=t["input_ns"]/1e6,check_ms=t["check_ns"]/1e6,dispatch_ms=t["dispatch_ns"]/1e6,
        other_ms=(t["wall_ns"]-t["input_ns"]-t["blocks_ns"])/1e6,
        cpu_ms=(t["cpu1"]-t["cpu0"])/1e6,alloc_B=t["alloc_B"],input_B=t["input_B"],
        possible=t["possible"],encodes=t["encodes"],encode_ms=t["encode_ns"]/1e6)
    return dict(**row,**{k:t[k] for k in ("made","added","offers","raw","supply_marks","logical165",
                      "drained","scans","created","cleared","synced","checks","views","dirty","writes")})


def charges(out,j,c,rows,seq):
    check(all(t["arm165"]==ord(j[-1]) for t in rows),"wrong arm")
    sample=[boundary(j,t) for t in seq if t["step"]%512 in (496,504,0,8)]
    out["boundaries"].extend(sample)
    out["terminal"].extend(boundary(j,rows[k]) for k in (len(rows)-17,len(rows)-9,len(rows)-1))
    keys=("added","offers","raw","supply_marks","scans","logical165","drained",
          "created","cleared","input_B","input_ns","check_ns","dispatch_ns")
    out["mutations"].append(dict(job=j,**{k:sum(t[k] for t in rows) for k in keys}))
    for label,part in (("drain",[t for t in seq if t["step"]%512==504]),
                       ("refill",[t for t in seq if t["step"]%512==0]),
                       ("other_delivery",[t for t in seq if t["made"] and t["step"]%512 not in (504,0)])):
        out["classes"].append(dict(job=j,kind=label,**prev.stats(part)))


def aggregate(root,exp):
    groups=defaultdict(list)
    def observe(out,j,c,rows,seq,enc,pauses):
        detail(out,j,c,rows,seq,enc,pauses)
        charges(out,j,c,rows,seq)
        groups[c[0],j[-1]].extend(seq)
    with exp.LAYOUT(),d.wide.old.rectangle():
        result=tables(root,exp,observe,False)
    for (n,arm),sample in groups.items():
        def mid(step,key):
            return median(t[key] for t in sample if t["step"]==step)/1e6
        result["groups"].append(dict(n=n,arm=arm,**prev.stats(sample),**{
            f"{key[:-3]}{k}_ms":mid(k,key) for k in (496,504,512,520) for key in
            ("wall_ns","input_ns","check_ns","dispatch_ns")}))
    return result


def report(root,out):
    write(aggregate(root,d),out)


if __name__=="__main__":
    cli(report)
