from unittest.mock import patch

import chain84_runs as d
from supply82_report import cli,analyze,write,prior,check


def paired(root,n,driver,number):
    costs={}

    def approval(meta):
        check(set(meta["costs"])==set(n.JOBS),"cost jobs")
        for job in n.JOBS:
            raw=meta["costs"][job]
            expected=[(kind,size) for size in n.SIZES for kind in ("CERT60","RELEASE60")]
            check([(k,size) for k,size,v in raw]==expected and all(v>0 for k,size,v in raw),"costs")
            for size in n.SIZES:
                costs[job,size]=tuple(v for k,count,v in raw if count==size)
        return costs

    with patch.object(prior,"approval",approval):
        tables=analyze(root/"runs",n,driver,number)
    for row in tables["pairs"]:
        size=row["n"]
        job=f'{row["group"]}A{number}'
        p,c=(sum(costs[job+arm,size]) for arm in "PC")
        row.update(p_charge_us=round(p/120000,3),delta_net_us=round(row["gain_us"]-(c-p)/120000,3))
    return tables


def report(root,out):
    with d.bind():
        write(paired(root,d.f,d,84),out)


if __name__=="__main__":
    cli(report)
