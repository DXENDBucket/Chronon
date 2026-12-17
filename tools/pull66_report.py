"""Separate the two interventions by phase. Pair within a JVM."""
import json
from unittest.mock import patch

import clock62_report as factorial
import pull66_runs as d
from cross61_report import analyze,write,cli


def tables(driver,data,contrasts):
    result=analyze(data,"PQBC",contrasts)
    del result["verdict"]
    with patch.object(factorial,"d",driver),patch.object(factorial,"CONTRASTS",contrasts):
        result["effects"]=list(factorial.effects(result["process"]))
    for row in result["process"]:
        kind=factorial.PHASES[row["phase"]]
        samples=[t for t in data[row["job"]][0] if t["t"]>=0 and t["arm"]==row["arm"]
                 and (kind is None or bool(t["made"])==kind)]
        row["mean_cycles"]=round(sum(t["cpu"]["cycles"] for t in samples)/len(samples))
        row["empty"]=sum(t["empty"] for t in samples)
    return result


def report(root,out):
    with patch.object(factorial,"d",d):
        data=factorial.read(root)
    result=tables(d,data,("PQ","BC","PB","QC","PC"))
    costs=json.loads((root/"runs/manifest.json").read_text())["costs"]
    result["costs"]=[]
    for j in d.JOBS:
        v=costs[j]
        d.check(set(v)=={"CERT60","BIND66","RELEASE60"} and min(v.values())>0,"admission")
        gains={p["contrast"]:p["mean_us"] for p in result["pairs"] if p["job"]==j and p["phase"]=="all"}
        result["costs"].append(dict(job=j,**v,net_BC_us=round(gains["BC"]-v["BIND66"]/64000,3),
                                    net_PC_us=round(gains["PC"]-sum(v.values())/64000,3)))
    write(result,out)


if __name__=="__main__":
    cli(report)
