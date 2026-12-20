"""Pair original and inline scheduling with and without the empty-region experiment."""
import service272_runs as d
from collections import defaultdict
from inline271_report import origins,prior,cli,prev,xcoord,check
from packet268_report import classify,verify,KEYS

PAIRS=[(str(i)+s,str(i+1)+s) for i,s in [(0,"EM"),(2,"EM"),(4,"EM"),(6,"BM")]]


def resolve(events):
    cause=None
    positions={}
    stop=0
    for e in events:
        if e["event"]=="order" and e["step"]<257:
            stop=e["ns"]
        if e["event"]=="vertical":
            check(not cause and e["c"] in (0,1),"movement marker")
            cause=e
        if e["event"]=="position":
            if cause:
                check(cause["step"]==e["step"] and cause["x"]==e["x"] and cause["ns"]<=e["ns"],
                      "missing position after collision")
                positions[e["x"],e["a"]]=dict(y=xcoord(cause["b"]),requested=xcoord(cause["a"]),
                    wrong=cause["c"],issued=e["ns"]-stop)
            cause=None
    check(not cause,"unfinished collision")
    return positions


def verify_gate(x,base,cut,player,chain,position,ack):
    """A new command may have taken effect between client prediction and server handling."""
    start,end=chain[0]["ns"],chain[-1]["ns"]
    check(base<=position["ns"]<=start<=end and position["target"]==chain[0]["a"]/2,
          "different server position")
    check(float(player)==x*16+10.5,"client acted elsewhere")
    status=classify([(e["event"],e["a"]) for e in chain])
    if status=="reach":
        check(cut<=position["ns"]<=start and position["x"]!=x,"unexpected distance rejection")
    else:
        check(status in ("use","awaiting") and position["x"]==x and end<cut,"unexpected use window")
        check(ack and ((ack["ns"]<start) if status=="use" else (ack["ns"]>=end)),"incorrect gate order")
    return status


def audit(tables,j,path,result,expected_inline=None):
    verify(tables,j,path,result)
    events=prev.parse(path/(j+"-visit.csv.gz"))
    orders=[e for e in events if e["event"]=="order"]
    ids=origins(events)
    for p in ids.values():tables["positions"].append(dict(job=j,**p))
    observed=[e for e in events if e["event"] in KEYS]
    check(all(e["x"] in range(32,225,32) for e in observed),"unknown target")
    packets=[v for v in observed if v["event"]=="packet"]
    check(len(packets)==len({v["b"] for v in packets})==7,"missing or repeated input")
    for act in [v for v in tables["action"] if v["job"]==j]:
        x=act["x"]
        at=next(e["ns"] for e in orders if e["x"]==x)
        cut=next(e["ns"] for e in orders if e["ns"]>at)
        chain=[e for e in observed if e["x"]==x]
        check(chain and act["called"]>=0,"missing use")
        key=chain[0]
        current=max((p for p in ids.values() if p["ns"]<=key["ns"]),key=lambda p:p["ns"])
        check(current["id"]==key["c"],"outdated position id")
        ack=next((v for v in events if v["event"]=="ack" and v["b"]==key["c"]
                  and v["x"]==current["x"]),None)
        status=verify_gate(x,at,cut,act["client_x"],chain,current,ack)
        check((act["server"]>=0)==(status=="use"),"effect")
        row=dict(job=j,x=x,status=status,called=act["called"],sequence=key["b"],teleport=key["c"],
            ack=ack["ns"]-at if ack else -1,packet=key["ns"]-at,handled=chain[-1]["ns"]-at,
            sim=act["sim"],cut=cut-at,server_x=key["a"]/2,client_x=act["client_x"],saved=act["saved"])
        tables["packet"].append(row)
        tables["gate"].append(dict(job=j,x=x,status=status,id=key["c"],actual=current["x"],
            correction=current["fast"],base=current["base"],incoming=current["incoming"],target=current["target"],
            position=current["ns"]-at,packet=row["packet"],ack=row["ack"],saved=row["saved"]))
    prior.confirmations(tables,j,events)
    tables["experience"].append(prior.experience(tables,j))
    row,=prev.read(path/f"{j}-inline.csv.gz")
    active=int(j[0])%2 if expected_inline is None else int(expected_inline)
    check(row["active"]==active and row["maps"]==3 and row["failed"]==row["nested"]==0 and
          0<=row["creator"]<=row["runs"] and 0<=row["chains"]<=row["runs"] and
          all(bool(row[k])==bool(active) for k in ("creator","creator_ns","runs","longest","chains")),
          "executor")
    tables["executor"].append(dict(job=j,**row))


def vertical(root,out,jobs):
    import csv
    with (out/"gate.csv").open() as f:gates=list(csv.DictReader(f))
    with (out/"visit.csv").open() as f:visits=list(csv.DictReader(f))
    tables=defaultdict(list)
    for j in jobs:
        events=prev.parse(root/"runs"/(j+"-visit.csv.gz"))
        positions=resolve(events)
        for (x,i),v in positions.items():
            tables["vertical"].append(dict(job=j,x=x,id=i,**v))
        for row in [q for q in gates if q["job"]==j]:
            x=int(row["x"])
            site=next(v for v in visits if v["job"]==j and int(v["x"])==x and v["cycle"]=="1")
            v=positions.get((x,int(row["id"])))
            check(not v or (row["correction"]=="0" and int(row["position"])==v["issued"]),"origin")
            kind="departed" if int(row["actual"])!=x else "collision" if v else "speed" if row["correction"]=="1" else "other"
            tables["reason"].append(dict(job=j,x=x,id=row["id"],kind=kind,
                 y=v["y"] if v else "",requested=v["requested"] if v else "",wrong=v["wrong"] if v else "",
                 send=site["send"],position=row["position"],packet=row["packet"],ack=row["ack"],
                 status=row["status"],saved=row["saved"]))
    prev.write(tables,out)


def aggregate(root,out,pairs=PAIRS,arm_key="caller"):
    """Pooled waits (not the average of percentiles). Keep E and B separate."""
    import csv
    import math
    def load(key):
        with (out/(key+".csv")).open(encoding="ascii") as f:return list(csv.DictReader(f))
    actions=load("confirm")
    tail=load("after")
    rows=[]
    for scan in ("E","B"):
        for arm in range(2):
            jobs=[pair[arm] for pair in pairs if pair[0][1]==scan]
            cases=[v for v in actions if v["job"] in jobs]
            loops=[]
            for j in jobs:
                raw=lambda k:prev.read(root/"runs"/f"{j}-{k}.csv.gz")
                loops.extend(prior.split(raw("loop"),raw("cover")))
            n=len(loops)
            cost={
                k:sum(v[k] for v in loops) for k in prior.COUNTS+prior.FIELDS}
            work=sorted(v["work"] for v in loops)
            check(n==768*len(jobs) and len(cases)==7*len(jobs),"pool coverage")
            def q(p):return work[math.ceil(n*p)-1]
            placed=[int(c["server"]) for c in cases if c["saved"]=="1"]
            rows.append(dict(scan=scan,**{arm_key:arm},trials=len(jobs),ticks=n,mean_ms=cost["work"]/n/1e6,
                p50_ms=q(.5)/1e6,p95_ms=q(.95)/1e6,p99_ms=q(.99)/1e6,max_ms=work[-1]/1e6,
                over50=sum(v>50_000_000 for v in work),busy=sum(v["submitted"]>=10000 and
                   v["unloading"]==0 for v in loops),attempts=len(cases),saved=len(placed),
                within250=sum(t<=250_000_000 for t in placed),
                awaiting=sum(c["status"]=="awaiting" for c in cases),
                departed=sum(c["status"]=="reach" for c in cases),
                tail_B=sum(int(v["alloc"]) for v in tail if v["job"] in jobs),
                **{k:cost[k] for k in prior.FIELDS+prior.COUNTS}))
    prev.write({"groups":rows},out)


def report(root,out):
    extra=[*prior.extras(d.JOBS),*(j+"-inline.csv.gz" for j in d.JOBS)]
    prev.report(root,out,d,lambda _:[],extra,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,272,{j:root/"runs" for j in d.JOBS},PAIRS)
    prev.write(tables,out)
    vertical(root,out,d.JOBS)
    aggregate(root,out)


if __name__=="__main__":cli(report)
