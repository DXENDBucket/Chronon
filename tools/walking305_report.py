"""Match each first input to the saved trajectory and check complete walking intervals."""
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
import argparse
import walking305_runs as d
import footprint305
import walk293_report as old
from revision290_report import rows,check,write
from resume296_report import q


def clock(tables,path,key):
    data=[{k:int(x) for k,x in r.items()} for r in rows(path/f"{key}-time.csv")]
    markers=rows(path/f"{key}-marks.csv")
    trajectory=rows(path/f"{key}-path.csv")
    check(len(markers)==7 and all(int(r["site"])==i for i,r in enumerate(markers,1)),"return sites")
    check(all(a["start"]+a["span"]==b["start"] and a["epoch"]<=b["epoch"]
              for a,b in zip(data,data[1:])),"noncontinuous intervals")
    check(all(0<=t["body"]<=t["work"]==t["span"]-t["idle"]<=t["span"] for t in data),"pacing")
    offsets=[t["epoch"]*1000000-t["start"] for t in data]
    drift=max(offsets)-min(offsets)
    first,last=int(trajectory[0]["epoch"]),int(trajectory[-1]["epoch"])
    check(int(markers[-1]["end"])<=first<last and all(int(a["epoch"])<=int(b["epoch"])
        for a,b in zip(trajectory,trajectory[1:])),"phase order")
    tables["bounds"].append(dict(job=key,start=first,end=last,elapsed=last-first,
        drift=drift,scans=sum(t["scans"] for t in data)))
    for phase,left,right in (("returns",int(markers[0]["start"]),int(markers[-1]["end"])),
                              ("walk",first,last)):
        # Keep only intervals lying wholly within the observed range.
        group=[a for a,b in zip(data,data[1:]) if left<=a["epoch"] and b["epoch"]<=right]
        check(group and (phase!="walk" or len(group)>=90),"no observation window")
        samples=[a["work"] for a in group]
        check(all(a["players"]==a["passes"]==2 for a in group),"both players")
        tables["pacing"].append(dict(job=key,phase=phase,n=len(group),elapsed_ms=right-left,
            mean=sum(samples)//len(samples),p50=q(samples,.5),p95=q(samples,.95),p99=q(samples,.99),
            maximum=max(samples),over=sum(a>50000000 for a in samples),longest=max(t["span"] for t in group),
            scans=sum(t["scans"] for t in group),opportunities=sum(t["passes"] for t in group)))
        tables["intervals"].extend(dict(job=key,phase=phase,**a) for a in group)


def verify(root,out,ref):
    with patch.object(old.d,"sources",d.sources),patch.object(old.d,"JOBS",d.JOBS):
        old.verify(root,out,ref)
    tables=defaultdict(list)
    for key in d.JOBS:clock(tables,root/"runs",key)
    write(tables,out)
    footprint305.report(root,out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"304")
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    verify(args.root,args.output,args.ref)
