"""Resolve every first attempt against recorded publication, send, handling and commit milestones."""
from collections import defaultdict
import csv
import gzip
from statistics import median
from visit255_report import check,cli,write

POINTS=("publish","send","apply","call","packet","effect")
LIMITS=(100,250,500,1000,5000)


def rows(folder,name):
    with (folder/(name+".csv")).open(encoding="ascii") as f:return list(csv.DictReader(f))


def cases(source):
    def keyed(name):
        data=[r for r in rows(source,name) if r.get("cycle","1")=="1"]
        by={(r["job"],int(r["x"])):r for r in data}
        check(len(data)==len(by),"duplicate "+name)
        return by
    actions,packets,gaps,visits=map(keyed,("action","packet","gaps","visit"))
    check(set(actions)==set(packets)==set(gaps)==set(visits),"station")
    for site,a in actions.items():
        p,g,v=packets[site],gaps[site],visits[site]
        j,x=site
        check(g["ready"]==v["publication"] and v["send"]==a["send"] and v["apply"]==a["apply"]
              and a["saved"]==p["saved"] and (p["status"]=="use")==bool(int(a["saved"])),"edge")
        values=[int(s) for s in (g["ready"],a["send"],a["apply"],a["called"],p["packet"],a["server"])]
        times=[t for t in values if t>=0]
        check(len(times)==5+int(a["saved"]) and times==sorted(times),"nonmonotonic milestones")
        check(sum(int(g[k]) for k in ("until2","between","during3","until11","finish"))==
              int(g["get_ns"])==int(v["get_ns"]),"get partition")
        item=dict(job=j,x=x,step=int(g["step"]),status=p["status"],saved=int(a["saved"]),
                  **dict(zip(POINTS,values)),sim=int(a["sim"]),ack=int(p["ack"]),cut=int(p["cut"]),
                  get_ns=int(g["get_ns"]),stage_gap=int(g["between"]),park=int(v["park_ns"]),gc=int(v["gc_ns"]))
        for k,start,end in zip(POINTS,[0]+values,values):
            item["to_"+k]=end-start if end>=0 else -1
        yield item


def first(row,ms):
    for k in POINTS:
        if row[k]<0:return row["status"]
        if row[k]>ms*1_000_000:return k
    return "built"


def account(tables,items,group_name,group):
    for scan in "BE":
        for arm in (-1,0,1):
            subset=[r for r in items if r["job"][1]==scan and (arm==-1 or group(r)==arm)]
            if not subset:continue
            tag=dict(scan=scan,**{group_name:arm},n=len(subset))
            for ms in LIMITS:
                counts={k:0 for k in (*POINTS,"awaiting","reach","built")}
                for row in subset:counts[first(row,ms)]+=1
                check(sum(counts.values())==len(subset),"unaccounted deadline")
                tables["first_missing"].append(dict(**tag,ms=ms,**counts))
            for k in (*("to_"+key for key in POINTS),"get_ns","stage_gap","park","gc"):
                a=sorted(row[k] for row in subset if row[k]>=0)
                if not a:continue
                tables["duration"].append(dict(**tag,key=k,available=len(a),total=sum(a),
                      median=median(a),maximum=a[-1],above100=sum(x>100_000_000 for x in a)))
    tables["contact"].extend(items)


def report(root,out):
    src=root.parent/"277"
    tables=defaultdict(list)
    items=list(cases(src))
    check(len(items)==56,"all stations")
    account(tables,items,"layer",lambda r:int(r["job"][0])%2)
    for row in items:
        job=row["job"]
        if row["get_ns"]<300_000_000:continue
        def read(key):
            with gzip.open(src/"runs"/f"{job}-{key}.csv.gz","rt",encoding="ascii") as f:
                return [r for r in csv.DictReader(f) if int(r["step"])==row["step"]+1]
        loop,=read("loop")
        sample,=[r for r in read("player242") if int(r["x"])==row["x"] and r["level"]=="11"]
        check(int(sample["ns"])==row["park"] and float(sample["px"])==16*row["x"]+10.5,"player attribution")
        tables["spike"].append(dict(job=job,x=row["x"],step=row["step"]+1,parks=sample["parks"],
            **{k:row[k] for k in ("get_ns","park","stage_gap","gc")},
            **{k:loop[k] for k in ("span","cpu","cycles","task_n","task_ns","task_wait_max","unload_ns")}))
    write(tables,out)


if __name__=="__main__":cli(report)
