"""Fixed two-phase exit in both arms. Audit all completion events and the bounded compressor."""
from collections import defaultdict
import csv
import json
from unittest.mock import patch

import parallel179_runs as d
import checkpoint174_report as base
from checkpoint174_report import check,write,cli


def verify(job,v,wire):
    check(list(v.keys())==d.KEYS and all(type(n)==int and n>=0 for n in v.values()),"counters")
    if job.endswith("P"):
        check(not any(v[k] for k in v if k!="init"),"baseline")
        return
    check(v["workers"]==4 and v["offered"]==112 and v["merged"]==0,"requests")
    check(sum(v[k] for k in ("used","full","oversized","invalid","rejected"))==112,"accounting")
    check(0<v["high"]<=d.CAPACITY and v["used"]>0 and
          0<v["packed"]+5*v["used"]<=wire and 0<v["verify"]<=v["encode"] and
          (v["used"]<112 or v["packed"]+5*112==wire),"buffer")
    check(v["invalid"]==v["rejected"]==v["oversized"]==0 and
          all(v[k]>0 for k in ("snapshot","validate","bytes","alloc")),"preparation")


def report(root,out):
    audit=base.audit
    def both(rows,c,j,chunks,route):
        check(rows[0]["tail170"]==1,"ordered drain")
        result=audit(rows,c,j[:-1]+"C",chunks,route)
        result["job"]=j
        return result
    with patch.object(base,"d",d),patch.object(base,"audit",both):
        base.report(root,out)
    folder=root/"56"
    data=defaultdict(list)
    trial=d.Trial(56)
    runs=json.loads((folder/"runs/manifest.json").read_text())["extra"]
    with (out/"totals.csv").open(newline="") as f:
        totals={(v["job"],v["scope"]):v for v in csv.DictReader(f)}
    for j in trial.JOBS:
        requests=base.read(folder/"requests"/(j+".csv.gz"))
        controlled=[r for r in requests if r["kind"]>=2]
        check(len(controlled)==112 and all(r["enter"]<r["file"] for r in controlled),"physical")
        # Compare actual physical order with the controlled input sequence.
        actual=sorted(controlled,key=lambda r:r["file"])
        check(actual==sorted(controlled,key=lambda r:r["enter"]),"storage order")
        first={(r["x"],r["z"]):r for r in controlled[:56]}
        for r in controlled[56:]:
            prev=first[r["x"],r["z"]]
            check(prev["done"]<=r["issue"] and prev["version"]<r["version"],"save order")
        wire=sum(r["bytes"] for r in controlled)
        stats=runs[j]["pool"]
        verify(j,stats,wire)
        data["pool"].append(dict(job=j,wire_B=wire,reordered=sum(x!=y for x,y in zip(actual,controlled)),**stats))
        if j.endswith("P"):
            for scope in ("tail","with_pre","full"):
                a,b=[totals[j[:-1]+arm,scope] for arm in "PC"]
                data["change"].append(dict(pair=j[:-1],scope=scope,
                    **{k:round(float(a[k])-float(b[k]),5) for k in
                       ("wall_ms","prep_ms","fence_ms","blocks_ms","encode_ms","p99_us","over50","alloc_B")},
                    speedup=round(float(a["wall_ms"])/float(b["wall_ms"]),5)))
    write(data,out)


if __name__=="__main__":
    cli(report)
