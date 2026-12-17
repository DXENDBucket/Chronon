"""Distinguish startup, regular delivery and terminal empty pulls on top-fed lines."""
from unittest.mock import patch

import supply82_runs as d
import stack81_report as s
from stack81_report import check,r,prior,cli,write


def analyze(folder,n,driver,number):
    meta=r.metadata(folder,n.JOBS,n.sources(),n.hashes(),n.plan,"PC")
    with patch.object(prior,"n",n):
        cost=prior.approval(meta)
    data={}
    fill=[]
    regular=[]
    audit=[]
    for job in n.JOBS:
        rows=list(n.annotated(n.h.host.records(folder/(job+".csv.gz")),job))
        gauges=r.pressure(folder/(job+"-pressure.csv"))
        check(len(gauges)==len(n.SIZES)*5,"window count")
        audit.append(dict(job=job,**r.prev.chronological(rows)))
        trimmed=[]
        sample=[]
        for i,size in enumerate(n.SIZES):
            part=rows[i*193:i*193+193]
            boot=part[:9]
            r.interval(boot,gauges[i*5])
            mark=driver.witness(part[8],size,8,0) if job.endswith("C") else -1
            fill.append(dict(job=job,n=size,marks_per_push=mark,**r.prev.stats(boot),**gauges[i*5]))
            for label,subset in (("cycle",[t for t in part[73:] if t["made"] and t["step"]<184]),
                                 ("drain",[part[184],part[192]]),
                                 ("advance",[t for t in part[73:] if not t["made"]])):
                check(len(subset)=={"cycle":13,"drain":2,"advance":105}[label],"subgroup")
                regular.append(dict(job=job,n=size,kind=label,**r.prev.stats(subset)))
            trimmed.extend(part[9:])
            sample.extend(gauges[i*5+1:i*5+5])
        data[job]=trimmed,sample
    tables=r.analyze(data)
    tables.update(fill=fill,regular=regular,audit=audit)
    tables["pairs"],tables["verdict"]=s.compare(tables["stages"],cost,n,number)
    return tables


def report(root,out):
    with d.bind():
        write(analyze(root/"runs",d.f,d,82),out)


if __name__=="__main__":
    cli(report)
