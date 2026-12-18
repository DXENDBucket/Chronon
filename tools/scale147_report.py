"""Pair runs on step and isolate the same synchronous deliveries in both executions."""
from unittest.mock import patch

import scale147_runs as d
import wide143_report as wide
from wide143_report import history,prior,check,write,cli,prev
from group142_report import data


def clean(row):
    return not any(row[key] for key in ("added","possible","encodes","saves"))


def paired(name,p,c):
    check(len(p)==len(c)==880,"count")
    kept=[]
    for x,y in zip(p,c):
        check(all(x[k]==y[k] for k in ("step","made","added","order")),"step")
        if x["made"] and clean(x) and clean(y):
            kept.append((x,y))
    check(kept,"empty intersection")
    for i,arm in enumerate("PC"):
        seq=[pair[i] for pair in kept]
        yield dict(pair=name,arm=arm,**prev.stats(seq),
                   blocks_over=sum(t["blocks_ns"]>wide.BUDGET for t in seq))


def busiest(job,rows):
    windows=[rows[i:i+20] for i in range(len(rows)-19)]
    def wall(seq):
        return sum(r["wall_ns"] for r in seq)
    span=max(windows,key=wall)
    peak=max(span,key=lambda r:r["wall_ns"])
    return dict(job=job,first=span[0]["step"],last=span[-1]["step"],work_ms=wall(span)/1e6,
                blocks_ms=sum(r["blocks_ns"] for r in span)/1e6,
                encoding_ms=sum(r["encode_ns"] for r in span)/1e6,
                encodes=sum(r["encodes"] for r in span),deliveries=sum(r["made"]>0 for r in span),
                peak_step=peak["step"],peak_ms=peak["wall_ns"]/1e6,
                possible_gc_ticks=sum(r["possible"]>0 for r in span))


def report(root,out):
    with patch.object(d.batch,"annotate",d.wide.annotate),patch.object(history,"overlay",wide.overlay):
        result=data(root,d)
        capacity=[]
        groups=[]
        samples={}
        clean_pairs=[]
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            wide.overlay(rows,enc,list(history.clocks(clock,gc)))
            capacity.append(wide.capacity(j,c,rows))
            samples[j]=rows[121:1001]
            groups.extend(wide.breakdown(j,samples[j]))
        for j in samples:
            if j.endswith("P"):
                clean_pairs.extend(paired(j[:-1],samples[j],samples[j[:-1]+"C"]))
    write(dict(**result,capacity=capacity,groups=groups,matched=clean_pairs,
               busiest=[busiest(j,rows) for j,rows in samples.items()]),out)


if __name__=="__main__":
    cli(report)
