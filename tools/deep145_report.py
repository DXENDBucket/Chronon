"""Include the final materialization, independently verify every physical slot, and split the observed tails."""
import json
import deep145_runs as d
import endurance135_report as previous
from group142_report import data,cli,check,write
from endurance135_report import history,prior,budgets,encoding_frontier,classify,features,layers


def exports(row):
    # A complete call covers 3,840 outputs, wholly before or after the last commit of the current tick.
    k,cuts=row["step"],row["encodes"]
    slots=[(max(0,s//8-1)+63)//64 for s in (k-1,k)]
    expected={3840*(i*slots[0]+(cuts-i)*slots[1]) for i in range(cuts+1)}
    check(row["items"] in expected and row["exports"]==3840*cuts,"complete output lists")


def report(root,out):
    result=data(root,d)
    path=root/"final"
    raw=json.loads((root/"runs/manifest.json").read_text())
    check(set(raw["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in previous.d.SLOTS} and
          d.lab.manifest(path)==raw["final"],"final records")
    records=[]
    by_depth=[]
    strata=[]
    frontier=[]
    budget=[]
    stages=[]
    for j,c,rows,clock,enc,gc,setup in history.read(root,prior.driver(d)):
        history.overlay(rows,enc,list(history.clocks(clock,gc)))
        check(sum(r["saves"] for r in rows)==2,"natural saves")
        if j.endswith("C"):
            for row in rows: exports(row)
        intervals=sorted((e["begin_ns"],e["end_ns"]) for e in enc if e["inside"])
        check(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),"overlapping encodes")
        sample=rows[121:12281]
        budget.extend(dict(job=j,**item) for item in budgets(sample))
        for name,part in (("all",sample),("delivery",[r for r in sample if r["made"]]),
                          ("ordinary",[r for r in sample if not r["made"]])):
            frontier.extend(dict(job=j,subset=name,**item) for item in encoding_frontier(part))
        by_depth.extend(dict(job=j,**r) for r in layers(rows,True))
        strata.extend(dict(job=j,**r) for r in classify(list(features(rows)))["summary"])
        for h,part in enumerate((sample[:6080],sample[6080:]),1):
            stages.append(dict(job=j,half=h,**history.stats(part),encodes=sum(t["encodes"] for t in part),
                encoding_ms=sum(t["encode_ns"] for t in part)/1e6,
                slow_with_encoding=sum(t["wall_ns"]>50_000_000 and t["encodes"]>0 for t in part)))
        for i in previous.d.SLOTS:
            records.append(dict(job=j,**previous.disk((path/f"{j}-{i}.bin").read_bytes(),i)))
    write(dict(**result,final=records,layers=by_depth,strata=strata,frontier=frontier,budgets=budget,halves=stages),out)


if __name__=="__main__":
    cli(report)
