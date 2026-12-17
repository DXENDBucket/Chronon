"""Check progress dirty marking, visible neighbor callbacks and rejection of an unknown block."""
import argparse
import csv
import json
from pathlib import Path
import tempfile

import scale59_runs as s
from scale59_runs import base,lab,check,ref
import guard49_report as old

EXP=lab.ROOT/"experiments/60"
CLOSED=EXP/"Closed60.java"
MIXIN=EXP/"Progress60.java"
SPY=[EXP/"Spy60.java",EXP/"Observer60.java"]
JOBS=["p60","c60","unsafe60"]


def sources():
    return s.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                          (CLOSED,MIXIN,*SPY,Path(__file__))}


def verify_rows(path,job):
    with path.open(encoding="utf8") as stream:
        raw=[{k:int(v) for k,v in t.items()} for t in csv.DictReader(stream)]
    check(len(raw)==24,"contract length")
    for i,t in enumerate(raw):
        sensor=int(8<=i<16)
        done=int(i%8==7)
        suppress=job=="unsafe60" or (job=="c60" and not sensor)
        notify=1+done-int(suppress)
        expected=dict(t=i,sensor=sensor,eligible=1-sensor,dirty=1+done,notify=notify,seen=notify*sensor,
                      input=1-done,progress=(i+1)%8,output=(i+1)//8)
        check(t==expected,f"{job} at {i}: {t}")
    return raw


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta["sources"]=sources()
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        a=ref.build(tmp,"A")
        meta["jars"]={"A":lab.digest(a)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            progress=MIXIN
            if job=="unsafe60":
                progress=ref.generated(folder,MIXIN,[("Closed60.enabled(machine)","true")])
            probe=ref.jar(folder,a,[*SPY,CLOSED,progress],["Spy60"]+([] if job=="p60" else ["Progress60"]))
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
            verify_rows(out/(job+".csv"),job)
    base.finish(meta,out)


def verify(out):
    meta=old.manifest(out,[j+".csv" for j in JOBS])
    original=json.loads(base.OLD.read_text())
    check(meta["jobs"]==JOBS and meta["sources"]==sources() and meta["flags"]==lab.FLAGS
          and meta["properties"]==lab.PROPS and meta["java"].split()==original["java"].split()
          and meta["jars"]["A"]==original["jars"]["A"] and len(set(meta["jars"].values()))==4,"contract")
    return {j:verify_rows(out/(j+".csv"),j) for j in JOBS}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.output)
    verify(args.output)
