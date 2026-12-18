"""Independently reconstruct the foreign transfer and acquisition schedule on top of the scalar oracle."""
import json
import re
from unittest.mock import patch

import lease151_runs as d
import overlay146_report as base
from overlay146_report import check,cli,prior

HEADER=["CHRONON module=alpha.First","CHRONON module=bridge.Relay","CHRONON module=beta.Second",
        "CHRONON modules=3",*prior.HEADER[3:5],"CHRONON installed=3","BARRIER_freeze"]


def relay(t):
    if t in (9,13):
        yield "SH expired="+str(t)
    if t not in (8,12):
        return
    for group in range(2):
        a,b,source=(3,5,1) if t==8 else (3,3,0)
        after=(a+1,b-1) if source else (a-1,b+1)
        for slot in (source,1-source):
            yield f"SH native={group}/{slot}/{after[slot]}"
        yield f"SH refresh={group}/{a}/{b}/{after[0]}/{after[1]}"


def model(policy):
    # The relay always acts between the two providers. It changes only input counts and
    # returns its loan before the second cancellation test. The sink trajectory stays the same.
    for t,(body,slots,signal,due) in enumerate(base.model("U" if policy=="U" else "C"),1):
        active=8<t<=12
        lines=[]
        for line in body:
            if line.startswith("SH read=0/"):
                lines.extend(relay(t))
                active=8<=t<12
            if active:
                fields=line.split("/")
                if line.startswith("SH op="):
                    fields[2:4]=[str(int(fields[2])+1),str(int(fields[3])-1)]
                if line.startswith("SH write=") and fields[1] in ("0","1"):
                    fields[2]=str(int(fields[2])+(1 if fields[1]=="0" else -1))
                line="/".join(fields)
            lines.append(line)
        a,b,sink,drain=slots
        yield lines,(a+int(active),b-int(active),sink,drain),signal,due


def verify(job,raw):
    if job in ("seed","inspect"):
        return prior.trace(job,raw),[]
    normalized=[]
    loads=[]
    reads=checks=refresh=overlays=0
    for line in raw:
        if line.startswith("SH tick="):
            step=int(line.split()[1].split("=")[1])
            reads=checks=refresh=overlays=0
        if line.startswith("SH refresh="):
            refresh+=2
            reads+=4
        if line.startswith("SH notice="):
            reads+=1
            checks+=1
        if line.startswith("SH inspect="):
            reads+=1
        if line.startswith("SH write=") and (job[0]=="U" or line.split("/")[1]!="2"):
            reads+=1
        if line.startswith("SH overlay="):
            overlays+=base.read(line)[1]
            line=base.read(line)[0]
        if line.startswith("SH acquire="):
            acquired=8*int(job[0]!="C" or step==(8 if job.endswith("resume") else 1))
            expected=(acquired,acquired,refresh,reads+acquired+8)
            check(line=="SH acquire="+"/".join(map(str,expected)),"acquisition "+job+str(step))
            loads.append(dict(job=job,tick=step,lookups=acquired,loads=acquired,refresh=refresh,
                              slot_reads=expected[-1],projected=overlays,checks=checks))
            continue
        normalized.append(line)
    rows=prior.trace(job,normalized)
    check([r["tick"] for r in loads]==[r["tick"] for r in rows],"read coverage")
    return rows,loads


def equivalent(a,b,name):
    def include(raw):
        return prior.observations([l for l in raw if not l.startswith("SH acquire=")],"all")
    prior.compare(include(a),include(b),name)


def report(root,out):
    path=root/"runs"
    names=[j+".txt" for j in d.JOBS]
    names.extend(j+p+s for j in d.JOBS for p in ("","-flush") for s in (".bin",".dat") if j!="seed" or s==".bin")
    m=prior.old.manifest(path,names)
    ref=json.loads((d.overlay.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==d.JOBS and m["base_world"]==d.BASE and set(m["worlds"])==set(d.JOBS)
          and m["sources"]==d.sources() and all(m[k]==ref[k] for k in
              ("flags","properties","libraries","bundle","mappings")),"inputs")
    check(set(m["modules"])=={"alpha.jar","beta.jar","anchor.jar"} and
          all(m["modules"][k]==v for k,v in ref["modules"].items()) and
          len(set(m["modules"].values()))==3,"three providers")
    data={j:(path/(j+".txt")).read_text(encoding="ascii").splitlines() for j in d.JOBS}
    for arm in "PC":
        equivalent(data[arm+"whole"],data[arm+"cut"]+data[arm+"resume"],arm+" cold")
    equivalent(data["Pwhole"],data["Cwhole"],"retained")
    ticks=[]
    counts=[]
    summary=[]
    with patch.multiple(prior,model=model,HEADER=HEADER):
        for j,lines in data.items():
            rows,loads=verify(j,lines)
            end=0 if j=="seed" else 7 if j.endswith("cut") else 18
            saved=prior.disk(path,j,end)
            check(saved==prior.disk(path,j+"-flush",end),"pre-stop")
            ticks.extend(rows)
            counts.extend(loads)
            summary.append(dict(job=j,stone=saved,signals="".join(str(r["signal"]) for r in rows),
                cancels=sum(r["cancels"] for r in rows),**{k:sum(r[k] for r in loads)
                for k in ("lookups","loads","refresh","slot_reads","projected","checks")}))
    signals={r["job"]:r["signals"] for r in summary}
    check(signals["Pwhole"]==signals["Cwhole"] and
          [i for i,(x,y) in enumerate(zip(signals["Pwhole"],signals["Uwhole"]),1) if x!=y]==[3],"pulse")
    prior.write(dict(summary=summary,ticks=ticks,counts=counts),out)


if __name__=="__main__":
    cli(report)
