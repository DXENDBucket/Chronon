"""Audit each injected collision cell against first receipt and the complete saved ground."""
import csv
import json
import gzip
from collections import defaultdict,Counter
import layer276_runs as d
import contact275_report as prev
from contact275_report import old,check,cli,prior


def guard(path,j,who):
    with (path/(j+"-"+who+"-cursor.csv")).open(encoding="ascii") as f:
        rows=list(csv.DictReader(f))
    check(rows and rows[0]==dict(event="guard",value="1") and
          all(r["event"] in ("cursor","raw","warp") for r in rows[1:]),"guard missing")
    counts=Counter(r["event"] for r in rows)
    grab=sum(v["event"]=="cursor" and int(v["value"])==0x34003 for v in rows)
    check(grab>0,"client never requested capture")
    return dict(job=j,client=who,grab=grab,cursor=counts["cursor"],raw=counts["raw"],warp=counts["warp"])


def proofs(tables,j,path,enabled=True,monitor=True):
    proof=json.loads((path/(j+"-proof.json")).read_text())
    seed=json.loads((path/"manifest.json").read_text())["snapshot"]
    check(proof["level"]==seed["level.dat"] and proof["floor"]==-61 and
          proof["material"]=="minecraft:grass_block" and
          all(f"region/r.{x}.0.mca" not in seed for x in range(1,8)),"not our level")
    if monitor:
        check(proof["samples"]>100 and proof["errors"]==0,"missing passive observation")
        tables["cursor"].append(dict(job=j,**{k:proof[k] for k in ("samples","limited","errors","max_gap_ns")}))
    for player in ("ChrononTest","ChrononTwo"):
        tables["guard"].append(guard(path,j,player))
    with gzip.open(path/(j+"-layer.csv.gz"),"rt",encoding="ascii") as f:
        cells=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    check(sorted(v["x"] for v in cells)==list(range(32,225,32)),"missing terrain")
    for cell in cells:
        check(cell["enabled"]==int(enabled) and cell["equal"]==1 and cell["expected"]==cell["actual"] and
              cell["served"]>=0 and (enabled or not cell["served"]),"layer mismatch")
        x=cell["x"]
        check(prev.support((path/f"{j}-site{x//32}.bin").read_bytes())==proof["material"],"persisted ground")
        tables["cells"].append(dict(job=j,**cell))
    return cells


def detailed(tables,j,path,result):
    old.audit(tables,j,path,result)
    cells=proofs(tables,j,path)
    used=defaultdict(int)
    def source(ev,events,origin,tag):
        if not prev.items(events,"layer"):return origin
        x=ev["x"]
        cell,=[v for v in cells if v["x"]==x]
        for marker in prev.items(events,"layer"):
            used[x]+=1
            check(marker["value"]==used[x] and marker["y"]==-61,"lookup count")
        check(origin=="missing" and all(v["value"]==cell["actual"] for v in prev.items(events,"material")),
              "not a missing read or different state")
        return "layer"
    prev.timeline(tables,j,path,source)
    check(all(used[v["x"]]==v["served"] for v in cells),"unaccounted service")
    check(all(v["before"] for v in tables["moves"] if v["job"]==j and v["source"]=="layer"),
          "template served after replacement")


def extras(jobs):
    return [*prior.extras(jobs),*(j+"-"+k for j in jobs for k in
            ("inline.csv.gz","layer.csv.gz","proof.json","ChrononTwo-cursor.csv","ChrononTest-cursor.csv"))]


def report(root,out):
    jobs=d.JOBS
    extra=[*extras(jobs),*(j+"-contact.csv.gz" for j in jobs)]
    old.prev.report(root,out,d,lambda _:[],extra,detailed)
    tables=defaultdict(list)
    prior.contrasts(tables,276,{j:root/"runs" for j in jobs},[("0BM","0EM")])
    old.prev.write(tables,out)
    old.vertical(root,out,jobs)


if __name__=="__main__":cli(report)
