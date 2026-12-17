"""Actual host lookup versus shadow policies. Never skip a real transfer."""
import argparse
import csv
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import guard49_report as old
import history50_runs as base
from guard49_contract import build,h,check,lab

EXP=lab.ROOT/"experiments/54"
JAVA=EXP/"Cache54.java"
JOBS=["cache54-0","cache54-1"]
CASES=("unchanged","first","last","dirty","handler","alias_control","grow","replace","detach","two")


def sources():
    return base.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (JAVA,Path(__file__))}


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources(),cases=CASES)
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        reference=build(tmp,"A")
        with patch.object(h,"TEST",JAVA):
            probe=h.compile_jar(tmp/"probe","probe",reference)
        meta["jars"]=dict(A=lab.digest(reference),probe=lab.digest(probe))
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                h.execute(Path(folder),reference,probe,h.SNAP,1,3,job,out)
    base.finish(meta,out)


def expected(op):
    if op=="detach":
        return "-","-","absent","absent","empty","-","-"
    left="stone" if op=="two" else "raw" if op=="first" else "empty"
    right="empty" if op in ("first","unchanged","alias_control") else "raw"
    item=right if left=="empty" else left
    full=item!="empty"
    return left,right,"stocked" if full else "empty","taken" if full else "empty",item,\
           "empty",right if left!="empty" else "empty"


def read(path):
    with path.open(encoding="utf8") as f:
        fields={"delay","age","notifications","same_barrel","same_cap","same_slots","old_mask","mask"}
        rows=[{k:int(v) if k in fields else v for k,v in t.items()} for t in csv.DictReader(f)]
    return rows


def verify(rows):
    check([(t["op"],t["delay"]) for t in rows]==[(op,d) for d in (0,1) for op in CASES],"cases")
    fields=("slot0","slot26","current","result","taken","rest0","rest26")
    for t in rows:
        op=t["op"]
        check(t["age"]==41+t["delay"] and t["before"]=="empty","precondition")
        check(tuple(t[k] for k in fields)==expected(op),"transfer or slot")
        old_mask=(1<<26) if op in ("alias_control","grow") else 0
        mask=-1 if op=="detach" else (old_mask | int(t["slot0"]!="empty") | (int(t["slot26"]!="empty")<<26))
        check(t["old_mask"]==old_mask and t["mask"]==mask,"identity mask")
        check(t["notifications"]>=0 and t["same_cap"] in (0,1) and t["same_slots"] in (0,1)
              and t["same_barrel"]==int(op not in ("replace","detach")),"observation")


def predictions(rows):
    verify(rows)
    for t in rows:
        # Would an optimizer reuse the last negative answer instead of running the hook?
        for policy,skip in [
            ("same_cap",t["same_cap"]),
            ("no_invalidation",not t["notifications"]),
            ("same_slots",t["same_cap"] and t["same_barrel"] and t["same_slots"]),
            ("canonical_now",t["mask"]==0),
            ("scan_now",t["current"]=="empty")
        ]:
            answer="empty" if skip else t["result"]
            yield dict(op=t["op"],delay=t["delay"],policy=policy,skip=int(skip),answer=answer,
                       expected=t["result"],error=int(answer!=t["result"]))


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[job+".csv" for job in JOBS])
    ref=json.loads(base.OLD.read_text())
    check(meta["jobs"]==JOBS and meta["cases"]==list(CASES) and meta["sources"]==sources() and
          meta["java"].split()==ref["java"].split() and meta["jars"]["A"]==ref["jars"]["A"] and
          meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS,"driver")
    tables=[read(path/(job+".csv")) for job in JOBS]
    for table in tables:
        verify(table)
    check(tables[0]==tables[1],"replay mismatch")
    decisions=list(predictions(tables[0]))
    summary=[]
    for d in (0,1):
        for policy in dict.fromkeys(t["policy"] for t in decisions):
            part=[t for t in decisions if t["policy"]==policy and t["delay"]==d]
            summary.append(dict(policy=policy,delay=d,cases=len(part),skips=sum(t["skip"] for t in part),
                errors=sum(t["error"] for t in part),misses=" ".join(t["op"] for t in part if t["error"])))
    out.mkdir(parents=True,exist_ok=True)
    old.write(out,"policies",decisions)
    old.write(out,"summary",summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--collect",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.collect:
        run(args.root/"runs")
    if args.output is not None:
        report(args.root,args.output)
    elif not args.collect:
        parser.error("choose --collect or --output")
