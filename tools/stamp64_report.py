"""Isolate a per-instance certificate from the existing identity table."""
import json
from statistics import mean
from unittest.mock import patch

import stamp64_runs as d
import clock62_report as counter
import cross61_report as r
from stamp64_runs import check,lab

CONTRASTS=("QP","QB","BC","PC")


def read(root):
    path=root/"runs"
    names=[j+s for j in d.JOBS for s in (".csv.gz","-cpu.csv.gz")]
    meta=r.old.manifest(path,["observer64.csv",*names])
    prev=json.loads(d.clock.WITNESS.read_text())
    check(meta["sources"]==d.sources() and meta["generated"]==d.hashes() and meta["jobs"]==d.JOBS and
          meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and meta["java"].split()==prev["java"].split()
          and meta["jars"]["A"]==prev["jars"]["A"] and len(set(meta["jars"].values()))==3 and
          meta["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS},"driver")
    d.verify_spy(path/"observer64.csv")
    data={}
    for j in d.JOBS:
        raw=d.h.host.records(path/(j+".csv.gz"))
        cpu=counter.measurements(path/(j+"-cpu.csv.gz"))
        with patch.object(counter.d,"modes",d.modes):
            rows=list(counter.join(j,list(d.annotated(raw,j)),cpu,meta))
        # This collector exports the tick clocks and CPU counters only.
        gauges=[]
        for i in range(0,len(rows),16):
            block=rows[i:i+16]
            gauges.append(dict(first_tick=block[0]["tick"],last_tick=block[-1]["tick"],
                               cycles=round(mean(t["cpu"]["cycles"] for t in block)),
                               cpu_changes=sum(t["cpu"]["first"]!=t["cpu"]["last"] for t in block)))
        cost=meta["costs"][j]
        check(set(cost)=={"TAG64","CERT60","RELEASE60"} and
              cost["CERT60"]>cost["TAG64"]>0 and cost["RELEASE60"]>0,"approval")
        data[j]=rows,gauges
    return data,meta["costs"]


def report(root,out):
    data,costs=read(root)
    tables=r.analyze(data,"PQBC",CONTRASTS)
    del tables["verdict"]
    effects=[]
    for phase in ("all","progress","finish"):
        for q in CONTRASTS:
            diffs=[t["mean_us"] for t in tables["pairs"] if t["phase"]==phase and t["contrast"]==q]
            effects.append(dict(phase=phase,contrast=q,positive=sum(t>0 for t in diffs),
                                avg_us=round(mean(diffs),3),min_us=min(diffs),max_us=max(diffs)))
    tables["effects"]=effects
    tables["costs"]=[]
    for j,v in costs.items():
        delta=next(t["mean_us"] for t in tables["pairs"] if t["job"]==j and t["phase"]=="all" and t["contrast"]=="BC")
        tables["costs"].append(dict(job=j,**v,gain_us=delta,
            charged_gain_us=round(delta-v["TAG64"]/64000,3)))
    r.write(tables,out)


if __name__=="__main__":
    r.cli(report)
