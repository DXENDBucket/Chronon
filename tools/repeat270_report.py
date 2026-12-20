"""Disjoint wall accounts and natural variability, from unaggregated #263 and #268-family trials."""
from collections import defaultdict
import csv
from itertools import combinations
from statistics import median
import repeat270_runs as d
import packet268_report as gates
from packet268_report import check,prev,cli

FIELDS="work player unload outside engine rest".split()
COUNTS="submitted unloading ready sent simulated saveChecks task_n pkt_out byte_out alloc cpu cycles".split()
EARLY="order footprint simulated holders ticking ready sent promoted submitted unloading".split()


def split(loop,cover):
    check(len(loop)==len(cover)==768,"incomplete run")
    out=[]
    for i,(l,c) in enumerate(zip(loop,cover),1):
        check(i==l["step"]==c["step"],"alignment")
        work=l["span"]-l["idle"]-l["yield_ns"]
        # aqv.m and aqb.processUnloads are disjoint here. Do not add a nested get or park again.
        player,unload=l["player_ns"],l["unload_ns"]
        outside=work-l["body"]-l["engine"]
        rest=l["body"]-player-unload
        check(min(rest,player,unload,outside,l["engine"])>=0,"nested or negative section")
        out.append(dict(l|c,work=work,player=player,unload=unload,outside=outside,rest=rest))
    return out


def periods(rows):
    for i in (-1,0,1,2,3,4,5):
        window=rows if i<0 else rows[128*i:128*(i+1)]
        record={k:sum(v[k] for v in window) for k in FIELDS+COUNTS}
        check(sum(record[k] for k in FIELDS[1:])==record["work"],"split")
        busy=[v for v in window if v["submitted"]>=10000 and v["unloading"]==0]
        yield dict(phase=i,n=len(window),**record,busy=len(busy),busy_ns=sum(v["unload"] for v in busy))


def contrasts(tables,n,paths,pairs):
    data={}
    sums={}
    for j,p in paths.items():
        read=lambda k:prev.read(p/f"{j}-{k}.csv.gz")
        data[j]=split(read("loop"),read("cover"))
        sums[j]=list(periods(data[j]))
        for v in sums[j]:
            tables["cost"].append(dict(round=n,job=j,**v))
        for v in data[j][127:151]:
            tables["start"].append(dict(round=n,job=j,step=v["step"],**{k:v[k] for k in EARLY+FIELDS}))
    for a,b in pairs:
        mode="same" if n in (263,270) and a[1]==b[1] else "paired"
        ids=dict(round=n,kind=mode,left=a,right=b)
        first={}
        for k in EARLY:
            pos=next((p["step"] for p,q in zip(data[a],data[b]) if p[k]!=q[k]),0)
            first[k]=pos
        tables["first"].append(dict(**ids,**first))
        for l,r in zip(sums[a],sums[b]):
            delta={k:r[k]-l[k] for k in FIELDS+COUNTS+["busy","busy_ns"]}
            tables["delta"].append(dict(**ids,phase=l["phase"],n=l["n"],**delta))


def comparisons(ids):
    for arm in "BE":
        yield from combinations([i+arm+"M" for i in ids],2)
    for i in ids:yield i+"BM",i+"EM"


def confirmations(tables,j,events):
    orders=[e for e in events if e["event"]=="order"]
    for p in [q for q in tables["packet"] if q["job"]==j]:
        x=p["x"]
        at=next(e for e in orders if e["x"]==x)
        start=at["ns"]
        end=start+p["cut"]
        acks=[e for e in events if e["event"]=="ack" and e["x"]==x and start<=e["ns"]<end]
        before=[e for e in acks if e["ns"]<start+p["packet"]]
        in_use=next(v for v in tables["action"] if v["job"]==j and v["x"]==x)
        check(p["saved"]==int(p["status"]=="use") and
              (not p["saved"] or in_use["before"]),"save and use differ")
        tables["confirm"].append(dict(job=j,x=x,status=p["status"],acks=len(acks),
            first=acks[0]["ns"]-start if acks else -1,before=len(before),teleport=p["teleport"],
            previous=before[-1]["b"] if before else -1,matched=p["ack"],packet=p["packet"],
            apply=in_use["apply"],sim=p["sim"],server=in_use["server"],cut=p["cut"],saved=p["saved"]))


def experience(tables,j):
    acts=[v for v in tables["confirm"] if v["job"]==j]
    check(len(acts)==7,"incomplete sites")
    def middle(k):
        seen=[v[k] for v in acts if v[k]>=0]
        return median(seen) if seen else -1
    return dict(job=j,submitted=sum(v["packet"]>=0 for v in acts),saved=sum(v["saved"] for v in acts),
        refused=sum(v["status"]=="awaiting" for v in acts),
        reblocked=sum(v["status"]=="awaiting" and v["before"]>0 for v in acts),
        early=sum(v["saved"] and (v["sim"]<0 or v["server"]<v["sim"]) for v in acts),
        apply=middle("apply"),packet=middle("packet"),server=middle("server"),
        within250=sum(0<=v["server"]<=250_000_000 and v["saved"] for v in acts))


def extras(jobs):
    for j in jobs:
        yield from (f"{j}-{k}" for k in ("proof.csv","actions.csv","player0.bin","player1.bin"))
        yield from (f"{j}-unvisited{i}.{suffix}" for i in (8,9) for suffix in ("txt","bin"))
        yield from (f"{j}-site{i}.bin" for i in range(1,8))


def audit(tables,j,path,result):
    gates.audit(tables,j,path,result)
    confirmations(tables,j,prev.parse(path/f"{j}-visit.csv.gz"))
    tables["experience"].append(experience(tables,j))


def historical(tables):
    base=d.EXP.parent/"263"
    paths={i+m+"M":base/("repeat/runs" if i=="3" else "runs") for i in "123" for m in "BE"}
    contrasts(tables,263,paths,comparisons("123"))
    with (base/"paired.csv").open() as f:
        for v in csv.DictReader(f):
            if v["primary"]!="1":continue
            period=next(r for r in tables["cost"] if r["round"]==263 and r["job"]==v["job"] and r["phase"]==-1)
            check(abs(period["work"]-float(v["mean_ms"])*768e6)<1 and
                  period["unloading"]==int(v["unloads"]) and period["simulated"]==int(v["simulations"]),"263")


def report(root,out):
    prev.report(root,out,d,lambda _:[],extras(d.JOBS),audit)
    tables=defaultdict(list)
    historical(tables)
    contrasts(tables,270,{j:root/"runs" for j in d.JOBS},comparisons("012"))
    prev.write(tables,out)


if __name__=="__main__":cli(report)
