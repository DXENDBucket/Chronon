"""Report paired power and commit effects with fixed progress and empty pulls."""
import json
from unittest.mock import patch

import power68_runs as d
from pull66_report import factorial,cli,tables,write


def report(root,out):
    with patch.object(factorial,"d",d):
        data=factorial.read(root)
    result=tables(d,data,("PQ","BC","PB","QC","PC"))
    costs=json.loads((root/"runs/manifest.json").read_text())["costs"]
    result["setup"]=[]
    for j in d.JOBS:
        v=costs[j]
        d.check(set(v)=={"CERT60","BIND66","RELEASE60"} and min(v.values())>0,"admission")
        pc=next(p["mean_us"] for p in result["pairs"] if p["job"]==j and p["phase"]=="all"
                and p["contrast"]=="PC")
        result["setup"].append(dict(job=j,**v,net_PC_us=round(pc-sum(v.values())/64000,3)))
    write(result,out)


if __name__=="__main__":
    cli(report)
