"""Experiment 30. Match 0/1/2 compression workers and audit ordered flush deadlines."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import fmean,median
import zipfile

import backlog_audit
import factor_report as base
import lanes_runs as run
from deadline_report import require
from factor_report import read,save
from lanes_bound import earliest
from overlap_report import FIELDS,serializer_rows

MODES=(0,1,2)
ORDERS=("0120","1201","2012","2102","1021","0210")
FORKS=range(len(ORDERS))


def plan(i,p):
    return 0,1,int(ORDERS[i][p])


def balance(orders):
    require(len(orders)==6 and all(len(s)==4 for s in orders),"design size")
    for half in (orders[:3],orders[3:]):
        require(all(sorted(col)==list("012") for col in zip(*half)),"position balance")
    require(tuple(s[::-1] for s in reversed(orders[:3]))==orders[3:],"time reversal")
    changes=Counter((a,b) for s in orders for a,b in zip(s,s[1:]))
    require(changes=={(a,b):3 for a in "012" for b in "012" if a!=b},"transition balance")


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    balance(ORDERS)
    require(tuple(meta["orders"])==run.ORDERS==ORDERS and
            tuple(meta["forks"])==run.FORKS==tuple(2*i for i in FORKS),"measurement order")
    require(meta["sources"]==run.sources() and meta["flags"]==run.lab.FLAGS,"sources and JVM")
    seed=meta["seed"]
    with zipfile.ZipFile(run.SNAP) as z:
        require(seed==json.loads(z.read("seed.json")),"snapshot")
    require(seed["properties"]==run.t.PROPS and seed["java"]==json.loads(run.t.PREV.read_text())["java"],"runtime")
    require(all(meta["sources"][k]==v for k,v in seed["sources"].items()),"generation sources")
    require(meta["checked"]==[f"1022,{f}" for f in run.FORKS],"reload")
    original=run.q.HERE/"runs"
    prior=json.loads((original/"manifest.json").read_text())
    prev=json.loads((run.spans.EXP/"runs/manifest.json").read_text())
    require(meta["control"]==prior["classes"]==prev["control"],"verification classes")
    # Shortening the path selector also shifts both nested classes' source lines.
    changed={f"research/deadlines/{k}.class" for k in ("Save15","Save15$Sample","Save15$Write","Span29")}
    require(meta["classes"].keys()==prev["classes"].keys() and
            {k for k,v in meta["classes"].items() if prev["classes"][k]!=v}==changed,"unexpected class changes")
    names=["contracts.txt","preflight.csv","prep.csv","other.csv","spans.csv",
           *(f"{k}{p}.csv" for p in range(4) for k in ("ticks","writes"))]
    require(meta["files"]=={f"{i}/{n}":run.lab.digest(root/str(i)/n) for i in FORKS for n in names},"raw data")
    for i in FORKS:
        run.previous.check_inputs(root,i)
    for p in range(4):
        name=f"6/writes{p}.csv"
        require(run.lab.digest(original/name)==prior["files"][name],"archive drift")
        a,b=read(original/name),read(root/"0"/f"writes{p}.csv")
        require(len(a)==len(b)==480 and all(x[k]==y[k] for x,y in zip(a,b)
                for k in (*FIELDS,"full","palettes","zlib")),"input drift")


def replay(spans,writes,threads):
    """Keep observed compute and region durations. Drop every other service cost."""
    jobs=[]
    offered=[]
    for s,w in zip(spans,writes,strict=True):
        cost=s["stop"]-s["start"]  # 0 on fallback
        region=w["file_stop"]-w["file_start"]
        jobs.append((w["request"],cost,region))
        offered.append((s["queued"] or w["offer_begin"],cost,region))
    fast=list(earliest(jobs,serial=False))
    one=list(earliest(jobs))
    queued=list(earliest(offered))
    for w,a,b,c in zip(writes,fast,one,queued,strict=True):
        require(a<=b<=c and a<=w["file_stop"],"order lower bound")
        if threads==1:
            require(c<=w["file_stop"],"single worker lower bound")
    return fast,one,queued


def service(spans,writes,ts,bs,w):
    threads=w["threads"]
    if threads:
        fast,one,queued=replay(spans,writes,threads)
    for j,b in enumerate(bs):
        start=j*40
        last=start+39
        g=spans[start:last+1]
        pairs=list(zip(g,writes[start:last+1],strict=True))
        # Count actual accepted jobs unfinished at storage entry. The endpoint
        # is encode stop, before future completion and before validation.
        busy=[s["stop"]-x["enter"] for s,x in pairs if s["stop"]>x["enter"]]
        boundary=bs[j+1]["first_request"] if j+1<len(bs) else None
        end=b["last_done"]
        require(end==writes[last]["done"],"unordered batch")
        b.update(serial=b["worker"]+b["offer"],jobs=sum(bool(s["thread"]) for s in g),
                 encode=sum(s["stop"]-s["start"] for s in g),queue=sum(s["start"]-s["queued"] for s in g),
                 unfinished=len(busy),residual=sum(busy),shared=sum(s["shared"] for s in g),
                 two=sum(s["two"] for s in g),ser_cpu=sum(s["cpu"] for s in g),ser_alloc=sum(s["alloc"] for s in g),
                 next_request=boundary,deadline_50=b["first_request"]+50_000_000,
                 unlimited=fast[last] if threads else None,single=one[last] if threads else None,
                 enqueued=queued[last] if threads else None)
        require(b["residual"]<=b["before"] and b["two"]<=b["shared"]<=b["serialize"],"time budget")
        if boundary is not None:
            require((end>boundary)==bool(bs[j+1]["prior"]),"handoff")
    for k in ("serial","unfinished","residual","shared","two","ser_cpu","ser_alloc"):
        w[k]=sum(b[k] for b in bs)
    require(w["serial"]<=w["elapsed"] and tuple(sum(b[k] for b in bs) for k in ("jobs","queue","encode"))==
            (w["prep_used"],w["prep_queue"],w["prep_encode"]),"service totals")
    for key in ("last_done","unlimited","single","enqueued"):
        for suffix,deadline in (("_miss","next_request"),("_50","deadline_50")):
            w[key+suffix]=None
            if threads or key=="last_done":
                w[key+suffix]=sum(b[key]>b[deadline] for b in bs if b[deadline] is not None)
    require(w["last_done_miss"]==w["crossings"],"handoff count")
    w["total_cpu"]=sum(t["cpu"] for t in ts[:12])+w["mailbox_cpu"]+w["prep_cpu"]


def measure(root,i):
    trace=read(root/str(i)/"spans.csv")
    require(len(trace)==1920,"span coverage")
    for ts,bs,w,bg,skipped in base.common.measure(root,i,plan):
        p=w["phase"]
        ws=read(root/str(i)/f"writes{p}.csv")
        base.check_mailbox(ws,skipped)
        for r in [*ts,*bs,w,*bg]:
            r.update(pair=i//3,path=w["threads"])
        records=serializer_rows([s for s in trace if s["phase"]==p],ws,ts,bs,w)
        service(records,ws,ts,bs,w)
        yield ts,bs,w,bg,records


def match(records):
    by_key={}
    for r in records:
        key=(r["pair"],r["phase"],r["row"],r["ordinal"])
        block=by_key.setdefault(key,{})
        require(r["path"] not in block,"duplicate arm")
        block[r["path"]]=r
    for key,g in sorted(by_key.items()):
        require(set(g)==set(MODES),"missing arm")
        require(len({tuple(s[k] for k in (*FIELDS,"tick")) for s in g.values()})==1,"different inputs")
        require(all(r["fork"]//3==key[0] and plan(r["fork"],key[1])[2]==m for m,r in g.items()),"wrong arm")
        require(all(0<=r["active"]<=m for m,r in g.items()) and not g[0]["shared"] and not g[1]["two"],
                "impossible worker count")
        r=g[0]
        item=dict(half=key[0],phase=key[1],row=key[2],ordinal=key[3],tick=r["tick"],x=r["x"],z=r["z"])
        for m in MODES:
            item.update({f"{k}_{m}":g[m][k] for k in ("fork","elapsed","active","shared","slot_full","gc_ms")})
        yield dict(**item,delta=g[1]["elapsed"]-g[2]["elapsed"])


PER_BATCH=("serialize","metadata","remaining","serial","mailbox_cpu","prep_cpu","prep_encode","prep_wait",
           "prep_snapshot","prep_validate","region","residual","shared","two","ser_cpu","ser_alloc","total_cpu")
OTHER=("mean","cpu","alloc","elapsed","tail","crossings","prep_full","gc_ms","over50","latency")


def handoffs(batches):
    """Signed lateness against each path's own next request. No cross-JVM clock subtraction."""
    groups={}
    for b in batches:
        if b["next_request"] is None:
            require(b["row"]==11,"missing boundary")
            continue
        key=b["pair"],b["phase"],b["row"]
        group=groups.setdefault(key,{})
        require(b["threads"] not in group,"duplicate handoff")
        group[b["threads"]]=b
    require(len(groups)==88,"handoff coverage")
    for (half,p,j),g in sorted(groups.items()):
        require(set(g)==set(MODES) and len({b["tick"] for b in g.values()})==1,"unmatched batch")
        item=dict(half=half,phase=p,row=j,tick=g[0]["tick"])
        for m in MODES:
            b=g[m]
            item[f"fork_{m}"]=b["fork"]
            item[f"gap_{m}"]=b["next_request"]-b["first_request"]
            for k in ("last_done","unlimited","single","enqueued"):
                if m or k=="last_done":
                    item[f"{k}_{m}"]=b[k]-b["next_request"]
        yield item


def comparisons(windows):
    # Positive means the first named arm cost more. Within a JVM the repeated
    # arm gets its two windows averaged, then each JVM gets equal weight.
    for kind,n in (("matched",8),("fork",6),("rotation",2)):
        for i in range(n):
            if kind=="matched":
                group=[w for w in windows if 4*w["pair"]+w["phase"]==i]
            elif kind=="fork":
                group=[w for w in windows if w["fork"]==i]
            else:
                # Each three-position rotation includes each arm once per
                # process and identical positions across processes.
                group=[w for w in windows if i<=w["phase"]<i+3]
            arms=[[w for w in group if w["threads"]==m] for m in MODES]
            if kind=="matched":
                require(all(len(g)==1 for g in arms) and len({w["zlib"] for w in group})==1,"triplet")
            elif kind=="fork":
                require(sorted(map(len,arms))==[1,1,2],"repeated arm")
            else:
                require(all(sorted(w["fork"] for w in g)==list(FORKS) for g in arms),"rotation imbalance")
            for x,y in ((1,2),(1,0),(2,0)):
                a,b=arms[x],arms[y]
                effect=dict(kind=kind,index=i,left=x,right=y,left_windows=len(a),right_windows=len(b))
                for k in (*PER_BATCH,*OTHER):
                    d=fmean(w[k] for w in a)-fmean(w[k] for w in b)
                    effect[k]=round(d/(12 if k in PER_BATCH else 1),3)
                yield effect


def sensitivity(effects):
    for kind in ("matched","fork"):
        for x,y in ((1,2),(1,0),(2,0)):
            group=[e for e in effects if (e["kind"],e["left"],e["right"])==(kind,x,y)]
            for k in (*PER_BATCH,*OTHER):
                diffs=[e[k] for e in group]
                reduced=[fmean(diffs[:i]+diffs[i+1:]) for i in range(len(diffs))]
                yield dict(kind=kind,left=x,right=y,metric=k,n=len(diffs),negative=sum(d<0 for d in diffs),
                           mean=round(fmean(diffs),3),median=median(diffs),low=min(diffs),high=max(diffs),
                           drop_low=round(min(reduced),3),drop_high=round(max(reduced),3))


def summary(ticks,windows):
    stats=base.common.summary(ticks,windows,column="threads",modes=MODES)
    for s in stats:
        if s["scope"]=="save":
            g=[w for w in windows if w["threads"]==s["threads"]]
            require(len(g)==8 and s["samples"]==96,"arm coverage")
            s.update({k:round(fmean(w[k] for w in g)/12,2) for k in (*PER_BATCH,"prep_queue")})
            s.update({k:sum(w[k] for w in g) for k in
                      ("unfinished","count_growth","count_only","writes","last_done_50")})
            s["over_budget"]=sum(w["serial"]>12*50_000_000 for w in g)
            for k in ("unlimited","single","enqueued"):
                for suffix in ("_miss","_50"):
                    key=k+suffix
                    s[key]=sum(w[key] for w in g) if s["threads"] else None
    return stats


def report(root,out):
    provenance(root)
    ticks,batches,windows,other,traces=[],[],[],[],[]
    for i in FORKS:
        for ts,bs,w,bg,ss in measure(root,i):
            ticks.extend(ts)
            batches.extend(bs)
            windows.append(w)
            other.extend(bg)
            traces.extend(ss)
    require((len(ticks),len(batches),len(traces))==(1728,288,11520),"coverage")
    for w,r in zip(windows,list(backlog_audit.audit(30,root,windows)),strict=True):
        w.update({k:r[k] for k in ("count_growth","count_only","rises","max_age_before")})
    totals=summary(ticks,windows)
    matched=list(match(traces))
    effects=list(comparisons(windows))
    for e in effects:
        if e["kind"]=="matched" and e["right"]==2:
            block=[r for r in matched if 4*r["half"]+r["phase"]==e["index"]]
            require(len(block)==480 and round(sum(r["delta"] for r in block)/12,3)==e["serialize"],
                    "serialization difference")
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in (("summary",totals),("windows",windows),("ticks",ticks),("batches",batches),
                      ("handoffs",list(handoffs(batches))),
                      ("matched",matched),("effects",effects),("sensitivity",list(sensitivity(effects)))):
        save(out,name,rows)
    save(out,"other",other,("fork","phase","pair","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    view(batches,out)
    print("Verified",len(ticks),"ticks,",len(traces),"writes,",len(matched),"input triplets,",
          sum(w["prep_full"] for w in windows),"fallbacks,",len(other),"other submissions")


def view(batches,out):
    keys=("fork","phase","tick","row","threads","wall","serialize","metadata","prior","prior_age",
          "unfinished","residual","slot_full","encode","region","shared","serial")
    rows=[]
    for b in sorted(batches,key=lambda b:(b["pair"],b["phase"],b["row"],b["threads"])):
        item={k:b[k] for k in keys}
        for k in ("next_request","last_done","unlimited","single","enqueued"):
            item[k]=None if b[k] is None else b[k]-b["first_request"]
        rows.append(item)
    template=Path(__file__).with_name("lanes_view.html").read_text(encoding="utf8")
    payload=json.dumps(rows,separators=(",",":"))
    (out/"lanes.html").write_text(template.replace("__DATA__",payload),encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.runs,args.output or args.runs.parent)
