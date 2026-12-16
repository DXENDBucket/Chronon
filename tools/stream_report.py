"""Experiment 27. Assess a forwarding stream timer against matched, untimed output streams."""
import argparse
import csv
import json
from pathlib import Path
import re
from statistics import fmean, median

import backlog_audit
import file_report as shared
import stream_runs as q
from deadline_report import require
from factor_report import save

# Counts in milliseconds, using the same >=10 ms cut as experiment 26 plus surrounding tails.
CUTS=(1,2,5,10,16,25,50)
PARTS=("before","first","between","second","after")
FIELDS=("fork","pair","phase","path","row","tick","wall","cpu","alloc","serialize","metadata","compress",
        "replace","level_cpu","level_overlap","gc_ms","pending")
CHECK="STREAM_OK snapshot, 7 single and 2 compound failures, overloads, overflow"


def read_stream(path):
    with path.open(newline="") as src:
        return [{k:v if k in ("sha256","header") else int(v) for k,v in r.items()} for r in csv.DictReader(src)]


def overlap(writes,x,y):
    # Disjoint RegionFile.write intervals have already been checked in shared.measure.
    return sum(max(0,min(w["file_stop"],y)-max(w["file_start"],x)) for w in writes)


def split(t,s,ws):
    require(t["tick"]==s["tick"] and t["row"]>=0,"tick alignment")
    require(s["calls"]==3443455 and s["bytes1"]==10 and 0<s["bytes2"]<=8192-10,"unexpected forwarding")
    require(s["header"]=="1f8b08000000000000ff" and re.fullmatch("[0-9a-f]{64}",s["sha256"]),"header or digest")
    stamps=[t["level_start"],s["begin1"],s["end1"],s["begin2"],s["end2"],t["level_stop"]]
    parts=dict(zip(PARTS,[b-a for a,b in zip(stamps,stamps[1:])]))
    require(min(parts.values())>=0 and sum(parts.values())==t["compress"],"stream timing")
    spans=[(s["begin1"],s["end1"]),(s["begin2"],s["end2"])]
    intersections=[overlap(ws,x,y) for x,y in spans]
    older=sum(overlap([w for w in ws if w["row"]<t["row"]],x,y) for x,y in spans)
    require(all(n<=y-x for n,(x,y) in zip(intersections,spans)) and
            older<=sum(intersections)<=t["level_overlap"],"region double count")
    return {**{k:t[k] for k in FIELDS},**parts,"bytes1":s["bytes1"],"bytes2":s["bytes2"],
            "first_overlap":intersections[0],"second_overlap":intersections[1],"old_overlap":older,
            "residual":t["compress"]-parts["first"]-parts["second"]}


def observed(root,index,runs):
    stamps=read_stream(root/str(index)/"stream.csv")
    require(len(stamps)==48,"missing stream")
    result=[]
    for ts,bs,w,bg,ws in runs:
        for t,b in zip(ts[:12],bs):
            d=split(t,stamps[len(result)],ws)
            d.update(prior=b["prior"],slot_full=b["slot_full"])
            result.append(d)
    return result


def match(details,ticks):
    # Key by the same input and role within the pair. The two Java processes share no clocks.
    plain=[t for t in ticks if not t["trace"] and t["row"]>=0]
    lookup={(t["pair"],t["tick"]):t for t in plain}
    require(len(lookup)==len(plain)==len(details)==192,"control count")
    for d in details:
        t=lookup.pop((d["pair"],d["tick"]),None)
        require(t is not None and all(t[k]==d[k] for k in ("path","row","phase")) and
                t["fork"]==(d["fork"]^1),"wrong peer")
        d.update({"base_"+k:t[k] for k in ("fork","wall","serialize","metadata","compress","replace","gc_ms")})


def thresholds(group,pair):
    """What the coarse timer can still rule out without instrumenting the two writes."""
    result=[]
    for cut in CUTS:
        n=cut*1_000_000
        first=[r["first"]>=n for r in group]
        second=[r["second"]>=n for r in group]
        outer=[r["compress"]>=n for r in group]
        possible=[r["base_compress"]>=n for r in group]
        require(all((not (a or b)) or c for a,b,c in zip(first,second,outer)),"write longer than parent")
        both=sum(x and y for x,y in zip(first,possible))
        # A timed first write over the cut, but a control outer interval below it,
        # certifies a discrepancy in this pair even without a control write timer.
        result.append(dict(pair=pair,cut_ms=cut,samples=len(group),first=sum(first),second=sum(second),
                           outer=sum(outer),base_upper=sum(possible),possible_both=both,
                           only_timed_certain=sum(first)-both,
                           delta_low=sum(first)-sum(possible),delta_high=sum(first)))
    return result


def stats(details):
    tails=[]
    costs=[]
    def groups():
        yield "all",-1,details
        for key in ("pair","path"):
            for k in range(4):
                yield key,k,[r for r in details if r[key]==k]
    for kind,index,rows in groups():
        n=len(rows)
        require(n==(192 if kind=="all" else 48),"unbalanced costs")
        if kind!="path":
            tails+=thresholds(rows,index)
        for field in (*PARTS,"residual","compress","base_compress","metadata","wall","base_wall"):
            values=sorted(r[field] for r in rows)
            def pct(p):
                return values[(p*n+99)//100-1]
            costs.append(dict(group=kind,index=index,metric=field,samples=n,mean=round(fmean(values),3),
                              p50=pct(50),p95=pct(95),p99=pct(99),max=values[-1],
                              at_least_10ms=sum(v>=10_000_000 for v in values)))
    return tails,costs


def sensitivity(pairs):
    rows=[]
    for path in (-1,0,1,2,3):
        x=[p for p in pairs if p["path"]==path]
        require(sorted(p["pair"] for p in x)==list(range(4)),"pair count")
        for k in ("mean","serialize","metadata","compress","replace","cpu","alloc","elapsed","serial","tail","latency"):
            values=[p[k] for p in x]
            omitted=[fmean(values[:j]+values[j+1:]) for j in range(4)]
            rows.append(dict(path=path,metric=k,positive=sum(v>0 for v in values),mean=round(fmean(values),3),
                             median=round(median(values),3),min_without=round(min(omitted),3),
                             max_without=round(max(omitted),3)))
    return rows


def report(root,out):
    meta=shared.provenance(root,q,("stream.csv",))
    require(meta["stream_check"]==CHECK,"missing stream behavior validation")
    ticks,batches,windows,others,details=[],[],[],[],[]
    for i,trace in enumerate(shared.OBS):
        runs=list(shared.measure(root,i))
        if trace:
            details.extend(observed(root,i,runs))
        for ts,bs,w,bg,ws in runs:
            ticks.extend(ts)
            batches.extend(bs)
            windows.append(w)
            others.extend(bg)
    require(len(ticks)==2304 and len(batches)==384,"tick coverage")
    match(details,ticks)
    pairs=shared.compare(windows)
    summary=shared.summary(ticks,windows)
    pressure=backlog_audit.history(root,windows)
    tails,costs=stats(details)
    for flag,field in [(0,"base_upper"),(1,"outer")]:
        rows=[s for s in summary if s["trace"]==flag and s["scope"]=="save" and s["path"]==-1]
        require(len(rows)==1 and rows[0]["compress10ms"]==next(t[field] for t in tails if
                t["cut_ms"]==10 and t["pair"]==-1),"coarse timer cross-check")
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in (("summary",summary),("windows",windows),("ticks",ticks),("batches",batches),
                      ("pairs",pairs),("sensitivity",sensitivity(pairs)),("thresholds",tails),
                      ("costs",costs),("details",details),("pressure",pressure)):
        save(out,name,rows)
    save(out,"other",others,("fork","phase","trace","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    template=Path(__file__).with_name("stream_view.html").read_text(encoding="utf8")
    examples=[]
    for r in pressure:
        if r["experiment"]==27 and r["count_only"]:
            series=[b for b in batches if (b["fork"],b["phase"])==(r["fork"],r["phase"])]
            examples.append(dict(**r,path=series[0]["path"],prior=[b["prior"] for b in series],
                                 ages=[b["prior_age"] for b in series],full=[b["slot_full"] for b in series]))
    data=json.dumps(dict(rows=details,examples=examples),separators=(",",":"))
    (out/"stream.html").write_text(template.replace("__DATA__",data),encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(details)*2,"timed writes,",sum(w["writes"] for w in windows),
          "chunks,",len(others),"other submissions,",sum(w["prep_full"] for w in windows),"fallbacks")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
