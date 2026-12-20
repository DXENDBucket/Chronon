"""Check stable membership, mailbox ordering, fault fallback and one rejected interleaving."""
import csv
import json
from collections import Counter,defaultdict
import blank262_runs as d
from visit255_report import check,write,cli


def report(root,out):
    path=root/"runs"
    meta=json.loads((path/"manifest.json").read_text())
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(files==meta["files"] and d.sources()==meta["sources"],"manifest")
    tables=defaultdict(list)
    history={}
    for mode in d.MODES:
        def rows(kind):
            with (path/f"{mode}-{kind}.csv").open(encoding="ascii") as f:return list(csv.DictReader(f))
        seq=rows("cases")
        seen={(r["case"],r["site"]):int(r["result"]) for r in seq}
        check(len(seq)==len(seen)==(38 if mode=="B" else 53),"scenario coverage")
        for kind in ("empty","current","old","boundary","missing","blend","wrong"):
            for position in ("outside","edge","point","again","cold"):
                check(seen[kind,position]==int(position!="outside" and kind in ("old","missing","blend")),"tag")
        for k in ("negative","positive","gap"):check(seen["corners",k]==int(k!="gap"),"relative index")
        history[mode]=seen
        proof=rows("proof")
        if mode=="B":
            check(not proof,"instrumented reference")
            continue
        for key,v in history["B"].items():check(seen[key]==v,"stable conditions")
        for k in ("pending","cancel","remove","overwrite"):
            check(seen[k,"inflight"]==seen[k,"cold"]==int(k in ("pending","cancel")),"pending")
        check(seen["failure","first"] and "injected first scan" in
              (path/f"{mode}-errors.txt").read_text(encoding="ascii"),"failure")
        check(len(proof)==53 and all(v["mode"]==mode and int(v["skip"])==
              (mode=="E" and v["eligible"]=="1") for v in proof),"coverage")
        reasons=Counter(r["reason"] for r in proof)
        check((reasons["pending"],reasons["writer"],reasons["no_header"])==(4,1,1),"missed guard")
        check(sum(int(v["aborted"]) for v in proof)==int(mode=="S"),"late shadow witness")
        tables["evidence"].append(dict(mode=mode,**dict(sorted(reasons.items())),
            eligible=sum(int(v["eligible"]) for v in proof),taken=sum(int(v["skip"]) for v in proof)))
    for (case,site),a in history["S"].items():
        e=history["E"][case,site]
        check((a,e)==(1,0) if case=="late" and site!="cold" else a==e,"unexpected divergence")
        if case in ("between","late"):check(a==1,"missing old record")
        tables["responses"].append(dict(case=case,site=site,raw=history["B"].get((case,site),-1),shadow=a,early=e))
    write(tables,out)


if __name__=="__main__":cli(report)
