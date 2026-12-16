"""Analyze experiment 28's within-JVM stream observation crossover."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import fmean

import backlog_audit
import crossover_runs as run
import file_report as shared
import paired_signs
import stream_report as stream
from deadline_report import require
from factor_report import save,summary
from queue_report import FIELDS,summarize

# A window and the following drain have no single observation state.
MIXED=(-1,)*8
BATCH=("prior","prior_age","slot_full")
MEASURES=("compress10","compress","metadata","wall","over50")
PAIR_KEYS=("previous","cpu","alloc","level_overlap","pending",*BATCH)


def check_design(masks):
    require(len(masks)==8,"process count")
    for i,mask in enumerate(masks):
        require(re.fullmatch("[01]{48}",mask) and
                all(mask[j:j+4].count("1")==2 for j in range(0,48,4)),"unbalanced mask")
        require(all(a!=b for a,b in zip(mask,masks[i^1])),"noncomplementary pair")
    for key in ("pair","phase","path"):
        for j in range(4):
            runs=[mask[12*p:12*p+12] for i,mask in enumerate(masks) for p in range(4)
                  if dict(pair=i//2,phase=p,path=int(shared.ORDERS[i//2][p]))[key]==j]
            require(len(runs)==8 and all(col.count("1")==4 for col in zip(*runs)),"position balance")
            counts=Counter(s[k:k+2] for s in runs for k in range(11))
            require(counts==dict.fromkeys(("00","01","10","11"),22),"carryover balance")


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    check_design(run.MASKS)
    require(meta["bits"]==run.BITS and tuple(meta["masks"])==run.MASKS,"schedule changed")
    require(meta["stream_check"]==stream.CHECK,"stream test")
    shared.verify_archive(root,run,meta,[("stream.csv","switch.csv")]*8)


def validate_log(mask,rows,stamps):
    expected=[260+250*p+r for p in range(4) for r in range(12)]
    require([s["tick"] for s in rows]==expected and [s["timed"] for s in rows]==list(map(int,mask)),
            "unexpected switch order")
    timed=[s for s in rows if s["timed"]]
    require(len(timed)==len(stamps)==24,"missing timer")
    require(all(re.fullmatch("[0-9a-f]{64}",s["sha256"]) and s["bytes"]>10 for s in rows),"bad reference")
    for x,y in zip(timed,stamps):
        require(x["tick"]==y["tick"] and x["sha256"]==y["sha256"] and x["bytes"]==y["bytes1"]+y["bytes2"],
                "capture and reference disagree")
    return {s["tick"]:s for s in stamps}


def measure(root,i):
    rows=stream.read_stream(root/str(i)/"switch.csv")
    stamps=validate_log(run.MASKS[i],rows,stream.read_stream(root/str(i)/"stream.csv"))
    for ts,bs,w,bg,ws in shared.measure(root,i,MIXED):
        details=[]
        previous=-1
        require(len(bs)==12 and len(ts)==72 and w["serial"]<=w["elapsed"],"window accounting")
        for t,b in zip(ts[:12],bs):
            s=rows[12*w["phase"]+t["row"]]
            require(t["tick"]==s["tick"]==b["tick"] and t["row"]==b["row"],"switch tick")
            t.update(trace=s["timed"],previous=previous,**{k:b[k] for k in BATCH})
            b.update(trace=s["timed"],previous=previous)
            previous=s["timed"]
            if t["trace"]:
                d=stream.split(t,stamps.pop(t["tick"]),ws)
                d.update({k:t[k] for k in PAIR_KEYS})
                details.append(d)
        require(len(details)==6,"six samples per window")
        yield ts,bs,w,bg,details
    require(not stamps,"orphan writes")


def pair(details,ticks):
    stream.match(details,ticks)
    by_id={(t["fork"],t["tick"]):t for t in ticks if t["row"]>=0}
    require(len(by_id)==384 and len({(d["pair"],d["tick"]) for d in details})==192,"pair coverage")
    for d in details:
        a=by_id[d["base_fork"],d["tick"]]
        require(a["previous"]==(-1 if d["row"]==0 else 1-d["previous"]),"complement history")
        d.update({"base_"+k:a[k] for k in PAIR_KEYS})
    details.sort(key=lambda d:(d["pair"],d["tick"]))


def block_scores(details):
    for group in range(4):
        for phase in range(4):
            block=[d for d in details if (d["pair"],d["phase"])==(group,phase)]
            require([d["row"] for d in block]==list(range(12)),"incomplete randomization block")
            require(all(d["path"]==int(shared.ORDERS[group][phase]) for d in block),"block path")
            r=dict(pair=group,phase=phase,path=block[0]["path"],samples=len(block))
            for prefix in ("","base_"):
                for k in ("compress","metadata","wall"):
                    r[prefix+k]=sum(d[prefix+k] for d in block)
                r[prefix+"compress10"]=sum(d[prefix+"compress"]>=10_000_000 for d in block)
                r[prefix+"over50"]=sum(d[prefix+"wall"]>50_000_000 for d in block)
            for k in MEASURES:
                r["delta_"+k]=r[k]-r["base_"+k]
            yield r


def tests(blocks):
    require(len(blocks)==16,"block count")
    for k in MEASURES:
        diffs=[b["delta_"+k] for b in blocks]
        units=1 if k in ("compress10","over50") else sum(b["samples"] for b in blocks)
        prob=paired_signs.tail(diffs)
        # Omit whole JVM pairs together, never a single input.
        rest=[sum(b["delta_"+k] for b in blocks if b["pair"]!=group) for group in range(4)]
        denom=1 if units==1 else units*3//4
        yield dict(metric=k,scale="count" if units==1 else "mean_ns",
                   control=round(sum(b["base_"+k] for b in blocks)/units,3),
                   timed=round(sum(b[k] for b in blocks)/units,3),
                   difference=round(sum(diffs)/units,3),nonzero=sum(x!=0 for x in diffs),
                   extreme=int(prob*2**16),assignments=2**16,p=float(prob),
                   min_without=round(min(rest)/denom,3),max_without=round(max(rest)/denom,3))


def first_bounds(details,tails):
    # Only the aggregate rows have 16 independent sign choices.
    for t in tails:
        if t["pair"]!=-1:
            continue
        cut=t["cut_ms"]*1_000_000
        lower,upper=[],[]
        for group in range(4):
            for phase in range(4):
                block=[d for d in details if d["pair"]==group and d["phase"]==phase]
                require(len(block)==12,"incomplete bounds")
                upper.append(sum(d["first"]>=cut for d in block))
                lower.append(upper[-1]-sum(d["base_compress"]>=cut for d in block))
        require((sum(lower),sum(upper))==(t["delta_low"],t["delta_high"]),"count bounds")
        lo,hi=paired_signs.bounds(lower,upper)
        yield dict(cut_ms=t["cut_ms"],delta_low=sum(lower),delta_high=sum(upper),
                   extreme_min=int(lo*2**16),extreme_max=int(hi*2**16),assignments=2**16,
                   p_min=float(lo),p_max=float(hi))


def observations(ticks):
    # Only per-tick clocks can be grouped by the within-window switch.
    active=[t for t in ticks if t["row"]>=0]
    yield "all",-1,active
    for key,n in (("fork",8),("pair",4),("path",4),("phase",4)):
        for i in range(n):
            yield key,i,[t for t in active if t[key]==i]
    for prev in (-1,0,1):
        yield "previous",prev,[t for t in active if t["previous"]==prev]
    for lag in (0,1):
        yield "backlog",lag,[t for t in active if (t["prior"]>0)==lag]


def arms(ticks):
    for key,i,group in observations(ticks):
        for flag in (0,1):
            ts=[t for t in group if t["trace"]==flag]
            if key!="backlog":
                require(2*len(ts)==len(group),"unbalanced "+key)
            if not ts:
                continue
            yield dict(group=key,index=i,trace=flag,**dict(zip(FIELDS,summarize(ts))),
                       over50=sum(t["wall"]>50_000_000 for t in ts),
                       compress10=sum(t["compress"]>=10_000_000 for t in ts),
                       gc_ms=sum(t["gc_ms"] for t in ts),
                       prior_nonzero=sum(t["prior"]>0 for t in ts),
                       **{k:round(fmean(t[k] for t in ts),3)
                          for k in ("serialize","metadata","compress","replace","level_overlap","prior","prior_age")})


def report(root,out):
    provenance(root)
    ticks,batches,windows,others,details=[],[],[],[],[]
    for i in range(8):
        for ts,bs,w,bg,ds in measure(root,i):
            ticks.extend(ts)
            batches.extend(bs)
            windows.append(w)
            others.extend(bg)
            details.extend(ds)
    require(len(ticks)==2304 and len(batches)==384,"tick coverage")
    pair(details,ticks)
    blocks=list(block_scores(details))
    effects=list(tests(blocks))
    tails,costs=stream.stats(details)
    limits=list(first_bounds(details,tails))
    observed=list(arms(ticks))
    for e in effects:
        for flag,k in enumerate(("control","timed")):
            a=next(r for r in observed if r["group"]=="all" and r["trace"]==flag)
            metric="mean" if e["metric"]=="wall" else e["metric"]
            require(abs(a[metric]-e[k])<0.01,"marginal reconciliation")
    pressure=list(backlog_audit.audit(28,root,windows))
    for w,r in zip(windows,pressure):
        w.update({k:r[k] for k in ("count_growth","count_only","rises","max_age_before")})
    totals=summary(ticks,windows)
    for s in totals:
        if s["scope"]=="save":
            g=[w for w in windows if w["path"]==s["path"]]
            s.update(count_growth=sum(w["count_growth"] for w in g),count_only=sum(w["count_only"] for w in g),
                     writes=sum(w["writes"] for w in g),end_pending=sum(w["end_pending"] for w in g))
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in (("summary",totals),("arms",observed),("blocks",blocks),("tests",effects),
                      ("thresholds",tails),("bounds",limits),("costs",costs),("details",details),
                      ("ticks",ticks),("batches",batches),("windows",windows)):
        save(out,name,rows)
    save(out,"other",others,("fork","phase","trace","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    template=Path(__file__).with_name("crossover_view.html").read_text(encoding="utf8")
    payload=dict(rows=details,blocks=blocks,tests=effects,limit=next(r for r in limits if r["cut_ms"]==10))
    page=template.replace("__DATA__",json.dumps(payload,separators=(",",":")))
    (out/"crossover.html").write_text(page,encoding="utf8",newline="\n")
    print("Verified",len(ticks),"ticks,",len(details),"pairs,",sum(w["writes"] for w in windows),
          "chunks,",len(others),"other submissions,",sum(w["prep_full"] for w in windows),"fallbacks")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",type=Path)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report(args.runs,args.output or args.runs.parent)
