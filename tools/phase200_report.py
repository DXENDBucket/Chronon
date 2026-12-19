"""Attribute periodic work without summing overlapping probes. Reuse all 198 behavior checks."""
from statistics import mean,median
from unittest.mock import patch

import phase200_runs as d
import factory198_report as f
from factory198_report import cli,read,write,check


def audit(rows,j):
    f.audit(rows,j)
    active=int(j[0]!="0")
    check(rows[0]["seq"]>=72 if j.startswith("3") else 0<rows[0]["seq"]<72,"phase shift")
    for i,r in enumerate(rows):
        check((r["seq"],r["scope"],r["root_n"])==(rows[0]["seq"]+i,active,1)
              and r["cycles"]>0 and r["host"]>=r["root_ns"]>0,"sample")
        for k,*_ in d.SITES:
            count,elapsed,size=[r[k+suffix] for suffix in ("_n","_ns","_B")]
            check(count>=0 and 0<=elapsed<=r["root_ns"] and 0<=size<=r["root_B"]
                  and (count>0 or elapsed==size==0),"inclusive "+k)
            if not active and k!="root":
                check(count==0,"control")
        if active:
            check(r["players_n"]==r["children_n"]==r["net_n"]==1 and
                  r["level_n"]==r["source_n"]==3 and 1<=r["blocks_n"]<=3,"coverage")
            check(r["children_ns"]>=r["level_ns"]+r["players_ns"]+r["net_ns"] and
                  r["level_ns"]>=r["source_ns"]+r["blocks_ns"] and
                  r["source_ns"]>=r["unload_ns"]>=r["save_ns"],"nesting")


def report(root,out):
    with patch.multiple(f.d,JOBS=d.JOBS,sources=d.sources):
        f.report(root,out)
    tables={"scopes":[],"events":[],"cycles":[]}
    for j in d.JOBS:
        rows=read(root/"runs"/(j+".csv.gz"))
        audit(rows,j)
        for r in rows:
            if r["seq"]==601 or r["save_B"]>10000 or r["alloc"]>=1000000 or r["host"]>=2000000:
                tables["events"].append(dict(job=j,**{k:r[k] for k in
                    ("step","seq","time","begin","host","engine","wall","cycles","alloc","players_ns","players_B",
                     "save_n","save_ns","save_B","unload_ns","blocks_ns","autosave_n")}))
        for part,arr in (("steady",rows[128:640]),("due",rows[128:640:8]),
                         ("quiet",[r for i,r in enumerate(rows[128:640]) if i%8])):
            tables["cycles"].append(dict(job=j,part=part,n=len(arr),mean_cycles=mean(r["cycles"] for r in arr),
                median_cycles=median(r["cycles"] for r in arr),first_seq=rows[0]["seq"],first_time=rows[0]["time"],
                total_B=sum(r["alloc"] for r in arr),mean_us=mean(r["wall"] for r in arr)/1e3))
            for k,*_ in d.SITES:
                calls=sum(r[k+"_n"] for r in arr)
                elapsed=[r[k+"_ns"]/1000 for r in arr]
                tables["scopes"].append(dict(job=j,part=part,name=k,calls=calls,n=len(arr),
                    mean_us=mean(elapsed),median_us=median(elapsed),max_us=max(elapsed),
                    mean_B=mean(r[k+"_B"] for r in arr)))
    write(tables,out)


if __name__=="__main__":
    cli(report)
