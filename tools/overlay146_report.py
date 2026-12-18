"""Check comparator calls from P, backing-store updates from the delayed schedule, and both disk cuts."""
import csv
import json
import re
from unittest.mock import patch
import shared139_report as prior
import overlay146_runs as d
from shared139_report import cli,check

MODEL=prior.model
TRACE=prior.trace
OBS=prior.observations


def model(policy):
    if policy!="C":
        yield from MODEL(policy)
        return
    physical=[0,0]
    logical=[0,0]
    for body,slots,signal,due in MODEL("P"):
        result=[]
        writes=[0,0]
        for line in body:
            write=re.fullmatch(r"SH write=([01])/2/(\d+)",line)
            if write:
                i,n=map(int,write.groups())
                logical[i]=n
                result.append(f"SH overlay={i}/{physical[i]}/{n}")
                continue
            barrier=re.match(r"SH (?:inspect=([01])/|op=([01])/E)",line)
            if barrier:
                i=int(barrier[1] or barrier[2])
                if physical[i]!=logical[i]:
                    physical[i]=logical[i]
                    result.append(f"SH write={i}/2/{logical[i]}")
                    writes[i]+=1
                line=re.sub(r"/E\d+/",f"/E{writes[i]}/",line)
            result.append(line)
        check(physical==logical==[slots[2]]*2,"stale backing")
        yield result,slots,signal,due


def read(line):
    m=re.fullmatch(r"(SH overlay=([01])/(\d+)/(\d+))/(\d+)",line)
    check(m is not None,"overlay format")
    checks=2 if m[2]=="0" else 0
    n=int(m[5])
    check(n>=checks and (checks or n==0),"projected reads")
    return m[1],n-checks


def trace(job,rows):
    data=[read(line)[0] if line.startswith("SH overlay=") else line for line in rows]
    with patch.object(prior,"model",model):
        return TRACE(job,data)


def observations(rows,mode):
    for line in OBS(rows,mode):
        if mode=="watched" and line.startswith(("SH write=0/2/","SH overlay=")):
            continue
        yield line


def report(root,out):
    path=root/"runs"
    raw=json.loads((path/"manifest.json").read_text())
    old=json.loads((d.old.EXP/"runs/manifest.json").read_text())
    check(raw["modules"]==old["modules"] and raw["host"]!=old["host"],"provider identity")
    extra=[]
    for j in ("Cwhole","Ccut","Cresume"):
        rows=(path/(j+".txt")).read_text().splitlines()
        count=0
        for line in rows:
            if line.startswith("SH tick="):
                step=int(line.split()[1].split("=")[1])
            if line.startswith("SH overlay="):
                hit,n=read(line)
                i,physical,logical=map(int,hit.split("=")[1].split("/"))
                extra.append(dict(job=j,step=step,group=i,physical=physical,logical=logical,non_probe_reads=n))
                count+=n
        check(count>0,"no actual slot reads")
    with patch.object(d.old,"sources",d.sources),patch.multiple(prior,model=model,trace=trace,observations=observations):
        prior.report(root,out)
    prior.write(dict(projections=extra),out)
    with (out/"ticks.csv").open() as stream:
        ticks=list(csv.DictReader(stream))
    fields=("shared","watched","checks","signal","cancels")
    series={arm:[{k:int(row[k]) for k in fields} for row in ticks if row["job"]==arm+"whole"]
            for arm in "PUC"}
    series["reads"]=[s for s in extra if s["job"]=="Cwhole" and s["group"]==0]
    template=(d.EXP/"pulse.template").read_text(encoding="utf8")
    (out/"pulse.html").write_text(template.replace("__PULSES__",json.dumps(series)),encoding="utf8",newline="\n")


if __name__=="__main__":
    cli(report)
