"""Recompute admission and deterministic order with the original 262 and 282 counterexamples."""
from collections import Counter,defaultdict
import json
import cell303_runs as d
from visit255_report import write,check,cli
from revision290_report import rows
from order274_report import jars


def evidence(p,mode):
    check(p and all(q["mode"]==mode and int(q["total"])==1024 and not int(q["aborted"]) for q in p),"scan")
    for q in p:
        valid=q["reason"] in ("blank","present")
        check(int(q["eligible"])==valid and (mode=="E" and q["served"]==q["possible"] or
            mode=="S" and q["served"]=="0"),"admission")
        room=1023 if not int(q["revoked"]) else int(q["revoked"])-1
        check(0<=int(q["possible"])<=room*valid and int(q["seen"])<=1024,"capacity")
        if q["reason"]=="blank":check(q["seen"]=="0" and room==int(q["possible"]),"holes")
    return dict(mode=mode,n=len(p),**{k:sum(int(q[k]) for q in p) for k in ("total","possible","served","old","ns")},
                revoked=sum(int(q["revoked"])>0 for q in p))


def report(root,out):
    path=root/"runs"
    meta=json.loads((path/"manifest.json").read_text())
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(files==meta["files"] and d.sources()==meta["sources"] and meta["runtime"]==jars(),"manifest")
    tables=defaultdict(list)
    prior=d.EXP.parent/"262/runs"
    for m in ("B","S","E"):
        data=rows(path/f"{m}-cases.csv")
        check(rows(prior/("B-cases.csv" if m=="B" else "S-cases.csv"))==data[:38 if m=="B" else 53],"old cases")
        if m=="B":continue
        proofs=rows(path/f"{m}-proof.csv")
        check(len(data)==95 and len(proofs)==81 and "injected first scan" in (path/f"{m}-errors.txt").read_text(),
              "coverage")
        tables["summary"].append(evidence(proofs,m))
        if m=="S":ref=data
        check(data==ref,"divergent order")
        check(Counter(int(q["revoked"]) for q in proofs if int(q["revoked"]))==
              Counter(k for target in (1,31,32,33,511,512,1023) for k in (target,target+1) if 1<=k<=1023),
              "invalidation")
        for a in data[53:]:
            _,index,shift=a["case"].split("_")
            check(int(index)==int(a["z"])*32+int(a["x"]) and
                  int(a["result"])==int(a["site"]=="cold" or shift=="0"),"order")
    for width in (1,32):
        earlier=rows(d.EXP.parent/f"282/runs/{width}-cases.csv")
        actual=[a["result"] for a in data if a["case"]=="write_1_0"]
        old=[a["result"] for a in earlier if a["case"]=="late"]
        check(actual==["1"]*3 and old==(["0","0","1"] if width==32 else actual),"282")
    tables["response"]=data
    write(tables,out)


if __name__=="__main__":cli(report)
