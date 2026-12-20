"""Require the unsafe foreign write as well as the owner-controlled outcomes."""
from collections import defaultdict
import csv
import json
import retain291_runs as d
from visit255_report import check,write,cli

EXPECTED=dict(empty=-1,initial=1,mutated=1,other=22,original=1,delete=-1,failed=2,reentrant=5,
              oversize=6,evicted=7,foreign=10,invalidated=10,reopened=10,replacement=11)


def report(root,out):
    path=root/"runs"
    meta=json.loads((path/"manifest.json").read_text())
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(files==meta["files"] and d.sources()==meta["sources"] and meta["runtime"],"manifest")
    tables=defaultdict(list)
    for mode in d.MODES:
        def fetch(k):
            with (path/f"{mode}-{k}.csv").open(encoding="ascii") as f:return list(csv.DictReader(f))
        cases=fetch("result")
        check([v["name"] for v in cases]==list(EXPECTED),"cases")
        for v in cases:
            name=v["name"]
            want=EXPECTED[name]
            reply=9 if name=="foreign" and mode=="live" else want
            check(int(v["reply"])==reply and int(v["disk"])==want and 0<=int(v["held"])<=4096,"value")
            if name in ("delete","failed","oversize","invalidated","reopened") or mode=="off":
                check(int(v["held"])==0,"stale entry")
            tables["boundary"].append(dict(mode=mode,**v))
        bins=fetch("retain")
        check(len(bins)==42 and all(v["mode"]==mode and v["closed"]=="1" and v["held"]=="0"
              and v["hooks"]=="3" and int(v["peak"])<=int(v["limit"])==4096 for v in bins),"worker")
        total=lambda k:sum(int(v[k]) for v in bins)
        check(total("mismatch")==int(mode=="shadow") and
              all(total(k)==int(mode!="off") for k in ("oversize","evict","late")),"limits")
        check(total("hits")==9*int(mode!="off") and total("reads")==16,"reads")
        tables["workers"].append(dict(mode=mode,**{k:total(k) for k in
            ("reads","hits","writes","retained","evict","late","oversize","mismatch")}))
    write(tables,out)


if __name__=="__main__":cli(report)
