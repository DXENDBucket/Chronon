"""Validate a standalone installation, cold origin, retry lineage and the independent scalar oracle."""
import hashlib
import json
import re

import cold162_report as cold
import demo169_runs as d
from cold162_report import oracle,check,old,write,cli


def installation(meta):
    ref=json.loads((cold.d.EXP/"runs/manifest.json").read_text())
    check(meta["sources"]==d.sources() and all(meta[k]==ref[k] for k in ("bundle","mappings","flags")),"inputs")
    files=meta["installation"]
    fixed={"chronon.py":d.build.runtime(),"expected.json":d.build.expected(),"demo.properties":d.build.shared.PROPS,
           "fixture.txt":"\n".join(d.build.shared.fixture())+"\n"}
    keys={"chronon.args","vanilla.args","chronon.jar"}|{"mods/"+j+".jar" for j,*_ in d.build.PROVIDERS}
    expected={k:hashlib.sha256(v.encode()).hexdigest() for k,v in fixed.items()}
    expected.update({f"lib/{i}.jar":sha for i,sha in enumerate(ref["libraries"])})
    check(set(files)==keys|set(expected) and all(files[k]==v for k,v in expected.items()) and
          all(re.fullmatch("[0-9a-f]{64}",v) for v in files.values()),"installation")


def lineage(events):
    results=[]
    seen=set()
    parent=""
    digest=""
    check(len(events)==len(d.JOBS),"launch count")
    for entry,(job,start,end,selected,kind) in zip(events,d.JOBS):
        check((entry["job"],entry["start"],entry["end"],entry["selected"])==(job,start,end,selected),"executed")
        run=entry["attempt"]
        check(entry["origin"]==parent and run not in seen and re.fullmatch("[0-9a-f]{32}",run),"ancestry")
        seen.add(run)
        published=job not in ("inspect","fault")
        check((entry["rc"]!=0)==(job=="fault"),"exit code")
        sha=entry["selected_digest"]
        check(entry["flushed"] and entry["stopped"]==(job!="fault") and re.fullmatch("[0-9a-f]{64}",sha),"lifetime")
        check(entry["chosen"]==(run if published else parent) and (sha!=digest)==published,"publication")
        results.append(dict(job=job,kind=kind,start=start,end=end,selected=selected,
                            published=int(published),clean=int(entry["stopped"]),rc=entry["rc"],before=entry["flush_markers"]))
        if published and job!="continuous":
            parent,digest=run,sha
    return results


def report(root,out):
    path=root/"runs"
    files=[job+ext for job,*_ in d.JOBS for ext in (".txt",".bin",".dat") if job!="seed" or ext!=".dat"]
    m=old.manifest(path,files)
    installation(m)
    boots=lineage(m["events"])
    rows=[]
    snaps=[]
    origins=set()
    for job,start,end,_,kind in d.JOBS:
        actual=(path/(job+".txt")).read_text().splitlines()
        if kind=="advance":
            rows.extend(cold.trace(job,actual,start,end))
            origins.add(int(actual[len(oracle.HEADER)].split("time=")[1])-start)
        else:
            oracle.prior.trace(job,actual)
        snaps.append(cold.disk(path,job,end))
    check(len(origins)==1,"extra startup tick")
    check((path/"fault.txt").read_bytes()==(path/"cancel.txt").read_bytes(),"retry")
    write(dict(boots=boots,ticks=rows,snapshots=snaps),out)


if __name__=="__main__":
    cli(report)
