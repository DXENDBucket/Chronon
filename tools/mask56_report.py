"""Independently model first-slot extraction and compare identity masks with exhaustive scans."""
import argparse
import csv
import json
from pathlib import Path

import guard49_report as old
import mask56_runs as m
from mask56_runs import check,lab

CASES=("empty","set","iterator","sub","swap","replaceAll","clear","remove","split","zero","grow",
       "load","stale","outside","outside_empty","restore","failed","loot","double")
FILLED={"set","iterator","sub","swap","replaceAll","split","grow","load","outside","failed","double"}


def read(path):
    with path.open(encoding="utf8") as f:
        return [{k:v if k=="op" else int(v) for k,v in row.items()} for row in csv.DictReader(f)]


def verify(rows,index):
    check([(t["slot"],t["op"]) for t in rows]==[(i,op) for i in range(27) for op in CASES],"coverage")
    for row in rows:
        i,op=row["slot"],row["op"]
        stock=(1<<i) if op in FILLED else 0
        if op=="double":
            stock|=1<<((i+1)%27)
        refs=1<<i if op=="zero" else stock
        tracked=index and op not in ("outside","outside_empty")
        mask=refs if tracked else -1
        loot=int(op=="loot")
        rest=stock&(stock-1)
        check((row["stock"],row["refs"],row["loot"],row["mask"])==(stock,refs,loot,mask),"before "+op)
        check((row["taken"],row["rest"],row["post_loot"])==(int(stock!=0),rest,0),"transfer "+op)
        check(row["skip"]==int(mask==0 and not loot),"shortcut "+op)
        # Single-item pulls leave a noncanonical empty stack in the source.
        check(row["post_refs"]==refs,"reference after "+op)
        check(row["post_mask"]==(row["post_refs"] if tracked else -1),"mask after "+op)


def compare(reference,index):
    verify(reference,False)
    verify(index,True)
    for a,b in zip(reference,index,strict=True):
        for key in ("op","slot","refs","stock","loot","taken","rest","post_refs","post_loot"):
            check(a[key]==b[key],"differential "+key)
    table=[]
    for op in CASES:
        part=[t for t in index if t["op"]==op]
        table.append(dict(op=op,cases=len(part),skipped=sum(t["skip"] for t in part),
                          taken=sum(t["taken"] for t in part),untracked=sum(t["mask"]<0 for t in part),
                          withheld_empty=sum(not t["stock"] and not t["skip"] for t in part),
                          wrong_skips=sum(t["skip"] and t["taken"] for t in part)))
    return table


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv" for j in m.JOBS])
    prev=json.loads(m.ref.FROZEN.read_text())
    check(meta["sources"]==m.sources() and meta["jobs"]==m.JOBS and meta["generated"]==m.hashes()
          and meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and
          meta["java"].split()==prev["java"].split() and meta["jars"]["A"]==prev["jars"]["A"]
          and len(set(meta["jars"].values()))==4,"driver")
    m.ref.check_reference(path/"frozen56.csv")
    check(meta["files"]["index56.csv"]==meta["files"]["replay56.csv"],"repeat")
    table=compare(read(path/"baseline56.csv"),read(path/"index56.csv"))
    out.mkdir(exist_ok=True,parents=True)
    old.write(out,"summary",table)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
