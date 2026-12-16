"""Experiment 31. Compare entry-time region activity and metadata tails on archived server clocks."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean

import crossover_report as crossover
import factor_report as factor
import file_report as files
import lanes_report as lanes
import overlap_report as spans
import stream_report as stream
from deadline_report import require
from entry_stats import JVM,WINDOW,WITHIN,contrasts,distribution,expected_edges,grouped,progress,quantile
from factor_report import read,save
from lab import ROOT,digest
from queue_report import FIELDS,summarize
from worker_timeline import Timeline

ARCHIVES=range(25,31)
MS=1_000_000
SLOW=10*MS
BUDGET=50*MS


def archive(number,root):
    """Reuse the original provenance checks and clock readers, not summary CSVs."""
    meta=json.loads((root/"manifest.json").read_text())
    if number==25:
        factor.balance(factor.ORDERS)
        factor.common.provenance(root,factor.q,factor.FORKS)
    elif number==26:
        files.provenance(root)
    elif number==27:
        require(files.provenance(root,stream.q,("stream.csv",))["stream_check"]==stream.CHECK,"stream guards")
    else:
        {28:crossover,29:spans,30:lanes}[number].provenance(root)
    return meta


def probe(number,t):
    if number==25:
        return "base"
    if number==30:
        return "span"
    return {26:"jfr",27:"stream",28:"stream",29:"span"}[number] if t["trace"] else "base"


def windows(number,root,i):
    reader={25:factor,26:files,27:files,28:crossover,29:spans,30:lanes}[number]
    runs=list(reader.measure(root,i))
    require(len(runs)==4,"missing window")
    stamps={}
    if number==26 and files.OBS[i]:
        details,_=files.inspect(root,i,runs)
        require(len(details)==48,"JFR coverage")
    if number==28 or (number==27 and files.OBS[i]):
        stamps={s["tick"]:s for s in stream.read_stream(root/str(i)/"stream.csv")}
        require(len(stamps)==(24 if number==28 else 48),"stream coverage")
    for ts,bs,w,bg,_ in runs:
        p=w["phase"]
        ws=read(root/str(i)/f"writes{p}.csv")
        require(len(ts)==72 and len(bs)==12 and len(ws)==480 and w["inversions"]==0,"window coverage")
        require(all(b["tick"]>ts[11]["tick"] for b in bg),"non-target save-phase write")
        line=Timeline([(x["file_start"],x["file_stop"],0) for x in ws if x["file_start"]<x["file_stop"]],1)
        records=[]
        for j,b in enumerate(bs):
            t=ts[j]
            require((t["fork"],t["phase"],t["tick"],t["row"])==(i,p,b["tick"],j),"tick identity")
            kind=probe(number,t)
            s=stamps.pop(t["tick"]) if kind=="stream" else None
            if s:
                stream.split(t,s,ws)
            records.append(record(number,t,b,kind,s,ws,line))
        history(records)
        yield records,dict(experiment=number,**{k:w[k] for k in
            ("fork","phase","reuse","threads","elapsed","tail","over50","crossings","growing","peak","prep_full",
             "writes","other","serial","prep_wait","prep_cpu","mailbox_cpu","prep_alloc","mailbox_alloc")},
            slow=sum(r["slow"] for r in records),longest=max(r["streak"] for r in records),
            active=sum(r["active"] for r in records),slow_active=sum(r["active"]*r["slow"] for r in records),
            idle_slow=sum((1-r["active"])*r["slow"] for r in records),
            drain_wall=sum(r["wall"] for r in ts[12:]),drain_over=sum(r["wall"]>BUDGET for r in ts[12:]))
    require(not stamps,"orphan stream clock")


def exposure(line,ws,a,b,row):
    live,(_,shared)=line.query(a,b)
    during=[w for w in ws if w["file_start"]<=a<w["file_stop"]]
    require(len(during)==live and live<=1 and 0<=shared<=b-a,"entry mismatch")
    if not live:
        return 0,shared,None,None
    w=during[0]
    require(w["row"]<=row and shared>0,"future batch")
    return 1,shared,w["row"],a-w["file_start"]


def prefix_max(ws,begin,at):
    """Longest single region write seen within this tick up to the level clock."""
    return max([0]+[min(at,w["file_stop"])-max(begin,w["file_start"]) for w in ws])


def crossing(prefix,cost,wall):
    require(0<=prefix<=prefix+cost<=wall,"clock ordering")
    if wall<=BUDGET:
        return "within"
    if prefix>BUDGET:
        return "before"
    return "during" if prefix+cost>BUDGET else "after"


def record(number,t,b,kind,s,ws,line):
    j=t["row"]
    a,z=t["level_start"],t["level_stop"]
    active,shared,source,age=exposure(line,ws,a,z,j)
    require(shared==t["level_overlap"] and z-a==t["compress"],"overlap check")
    batch=ws[j*40:j*40+40]
    require(all(w["submit"]<=a and w["row"]==j for w in batch),"unfinished submission")
    signature=[[w[k] for k in ("row","x","z","full","palettes","zlib")] for w in batch]
    key=sha256(json.dumps(signature,separators=(",",":")).encode()).hexdigest()
    # Exploratory precursor. Censor both ends, including requests from an older batch.
    longest=prefix_max(ws,t["begin"],a)
    # No duration-dependent quantity used to define 'active' or 'backlog'.
    item=dict(experiment=number,**{k:t[k] for k in (*WINDOW[1:],"tick","row","threads","reuse")},
              probe=kind,layout=t.get("layout",0),signature=key,prior=b["prior"],prior_age=b["prior_age"],
              backlog=int(b["prior"]>0),slot_full=b["slot_full"],active=active,source=source,age=age,
              prefix=a-t["begin"],prefix_max=longest,touched=int(shared>0),
              crossing=crossing(a-t["begin"],z-a,t["wall"]),residual=t["wall"]-(z-a),
              **{k:t[k] for k in ("level_start","level_stop","level_overlap","compress",
              "level_cpu","replace","metadata","serialize","wall","cpu","alloc","heap","gc_ms","pending")},
              slow=int(z-a>=SLOW),over50=int(t["wall"]>BUDGET),gc=int(t["gc_ms"]>0))
    markers=[w[k] for w in ws for k in ("file_start","file_stop")]
    bounds,inside=progress(a,z,markers)
    item.update(**bounds,markers=" ".join(map(str,inside)))
    for index in ("1","2"):
        if s:
            lo,hi=s["begin"+index],s["end"+index]
            bounds,_=progress(lo,hi,markers)
            item.update({f"write{index}_{k}":v for k,v in dict(cost=hi-lo,**bounds).items()})
        else:
            item.update({f"write{index}_{k}":None for k in ("cost",*bounds)})
    if s:
        first,overlap,_,_=exposure(line,ws,s["begin1"],s["end1"],j)
        cost=s["end1"]-s["begin1"]
        item.update(first=cost,first_active=first,first_shared=overlap,first_slow=int(cost>=SLOW))
    else:
        item.update(first=None,first_active=None,first_shared=None,first_slow=None)
    return item


def history(rows):
    """Reset at each window. Prior outcome is known before the current observation."""
    prev=None
    for j,r in enumerate(rows):
        require(r["row"]==j,"unordered history")
        r.update(prev_slow=None if prev is None else prev["slow"],
                 prev_active=None if prev is None else prev["active"],
                 streak=(1+(prev["streak"] if prev else 0)) if r["slow"] else 0)
        prev=r


def sets(rows,fields):
    yield "all","all",rows
    for name in fields:
        for (value,),group in sorted(grouped(rows,(name,)).items()):
            yield name,value,group


def summary(rows):
    for by,val,group in sets(rows,("experiment","probe","phase","threads","reuse","backlog","gc")):
        for active in (0,1):
            g=[r for r in group if r["active"]==active]
            if not g:
                continue
            costs=sorted(r["compress"] for r in g)
            slow=sum(r["slow"] for r in g)
            yield dict(by=by,value=val,active=active,**dict(zip(FIELDS,summarize(g))),
                       slow=slow,slow_fraction=round(slow/len(g),9),over50=sum(r["over50"] for r in g),
                       touched=sum(r["touched"] for r in g),gc_ms=sum(r["gc_ms"] for r in g),
                       **{k:round(fmean(r[k] for r in g),3) for k in ("compress","metadata","level_overlap",
                                                                 "level_cpu","serialize","pending","prior")},
                       **{f"compress{p}":costs[(len(g)*p+99)//100-1] for p in (50,95,99,100)})


def comparisons(rows):
    def emit(group,fields,signal,mode,by="all",value="all",metrics=("slow","compress","metadata","wall","over50")):
        for stats in contrasts(group,fields,signal,metrics):
            yield dict(by=by,value=value,mode=mode,**stats)
    # Match verified per-batch fingerprints, tick number, path, observation
    # and archive, leaving the JVM free to vary. No use of cross-JVM epochs.
    same=("experiment","tick","layout","reuse","threads","probe","signature")
    for by,value,g in sets(rows,("experiment","probe","phase","threads","reuse","backlog","gc")):
        yield from emit(g,WITHIN,"active","window",by,value)
        if by in ("experiment","all"):
            yield from emit(g,same,"active","repeat",by,value)
    yield from emit(rows,(),"active","pooled")
    yield from emit(rows,WITHIN+("backlog",),"active","prior")
    yield from emit([r for r in rows if not r["gc"]],WITHIN+("backlog",),"active","prior_no_gc")
    yield from emit(rows,WITHIN+("prev_slow",),"active","history")
    yield from emit(rows,WITHIN,"touched","any_overlap")
    yield from emit(rows,WITHIN,"active","entry_costs",metrics=("prefix","serialize","prefix_max","level_cpu"))
    for n in (27,28,None):
        timed=[r for r in rows if r["first"] is not None and (n is None or r["experiment"]==n)]
        yield from emit(timed,WITHIN,"first_active","first_write","experiment" if n else "all",n or "all",
                        ("first_slow","first"))
    # Exploratory exclusion of windows with extreme durations for influence
    # analysis. The primary result always retains every slow call.
    for cutoff in (50,100,500):
        reduced=[r for g in grouped(rows,WINDOW).values() if max(t["compress"] for t in g)<cutoff*MS for r in g]
        yield from emit(reduced,WITHIN,"active","max_below","ms",cutoff)


def histories(rows):
    """Reference only. No assumption that the real positions were randomized."""
    for by,val,g in sets(rows,("experiment",)):
        chunks=list(grouped(g,WINDOW).values())
        require(all([t["row"] for t in w]==list(range(12)) for w in chunks),"window history")
        hist=distribution(chunks)
        total=sum(hist.values())
        means=[expected_edges(chunks,k) for k in (("experiment","probe"),(*JVM,"probe"),WITHIN)]
        require(means[-1]==Fraction(sum(n*v for n,v in hist.items()),total),"reference mean")
        yes=[t for t in g if t["prev_slow"]==1]
        no=[t for t in g if t["prev_slow"]==0]
        seen=sum(t["slow"] for t in yes)
        require(len(no)+len(yes)==11*len(chunks) and seen==sum(t["streak"]>=2 for t in g),"transition count")
        yield dict(by=by,value=val,windows=len(chunks),first_slow=sum(w[0]["slow"] for w in chunks),
                   prev_fast=len(no),after_fast=sum(t["slow"] for t in no),prev_slow=len(yes),after_slow=seen,
                   longest=max(t["streak"] for t in g),runs=sum(t["streak"]==1 for t in g),
                   **{k:round(float(v),8) for k,v in zip(("round_mean","fork_mean","window_mean"),means)},
                   ref025=quantile(hist,1,40),ref975=quantile(hist,39,40),ways=total,
                   at_most=sum(v for n,v in hist.items() if n<=seen),
                   at_least=sum(v for n,v in hist.items() if n>=seen))


def screens(rows):
    """Explore possible warning signals available when the call begins."""
    groups=list(sets(rows,("experiment","gc")))
    groups.append(("prefix","below50",[r for r in rows if r["prefix"]<BUDGET]))
    for by,val,g in groups:
        for name,cuts in (("active",(1,)),("age",(1,2,5,10)),("prefix_max",(1,2,5,10))):
            for cut in cuts:
                threshold=cut if name=="active" else cut*MS
                data=[dict(r,flag=int((r[name] or 0)>=threshold)) for r in g]
                hits=[t for t in data if t["flag"]]
                shifts=list(contrasts(data,WITHIN,"flag",("slow","over50")))
                yield dict(by=by,value=val,signal=name,cut_ms=None if name=="active" else cut,
                           n=len(g),flagged=len(hits),forks=len(grouped(hits,JVM)),mixed=shifts[0]["mixed"],
                           slow=sum(t["slow"] for t in g),slow_hit=sum(t["slow"] for t in hits),
                           over50=sum(t["over50"] for t in g),over_hit=sum(t["over50"] for t in hits),
                           compress=sum(t["compress"] for t in g),captured=sum(t["compress"] for t in hits),
                           slow_difference=shifts[0]["difference"],over_difference=shifts[1]["difference"])


def budgets(rows):
    """Accounting only. Hold every other duration fixed, including actual waits."""
    for by,val,g in sets(rows,("experiment","probe","active")):
        for flag in ("all",0,1):
            selected=[r for r in g if flag=="all" or (r["prefix_max"]>=SLOW)==flag]
            hist=Counter(r["crossing"] for r in selected)
            hits=[r for r in selected if r["over50"]]
            require(len(hits)+hist["within"]==len(selected),"slow tick classification")
            yield dict(by=by,value=val,prefix10=flag,n=len(selected),over50=len(hits),
                       before=hist["before"],during=hist["during"],after=hist["after"],
                       **{f"cap_{cap}":sum(t["residual"]+min(cap*MS,t["compress"])>BUDGET for t in hits)
                          for cap in (0,1,2,5,10)},
                       without_metadata=sum(t["wall"]-t["metadata"]>BUDGET for t in hits))


def collect():
    records=[]
    costs=[]
    sources=[]
    baseline=None
    for number in ARCHIVES:
        root=ROOT/f"experiments/{number}/runs"
        meta=archive(number,root)
        fixed=[meta[k] for k in ("seed","flags","hardware","logical")]
        if baseline is None:
            baseline=fixed
        require(fixed==baseline,"snapshot, hardware or Java changed")
        n=len(meta["checked"])
        require(n==(6 if number==30 else 8),"process count")
        sources.append(dict(experiment=number,base=meta["base"],manifest=digest(root/"manifest.json"),
                            files=len(meta["files"]),forks=n,windows=4*n,save_ticks=48*n,drain_ticks=240*n))
        for i in range(n):
            for rows,cost in windows(number,root,i):
                records.extend(rows)
                costs.append(cost)
    require(len(grouped(records,(*WINDOW,"row")))==len(records)==2208 and len(costs)==184,"clock coverage")
    require(Counter(r["probe"] for r in records)==dict(base=1152,jfr=192,stream=384,span=480),"probe coverage")
    require(sum(w["writes"] for w in costs)==88320,"incomplete writes")
    return records,costs,sources


def report(out):
    rows,costs,sources=collect()
    out.mkdir(parents=True,exist_ok=True)
    for name,data in (("inputs",sources),("ticks",rows),("windows",costs),("summary",summary(rows)),
                      ("differences",comparisons(rows)),("adjacent",histories(rows)),("signals",screens(rows)),
                      ("budgets",budgets(rows))):
        save(out,name,list(data))
    view(rows,out)
    print("Verified",len(costs),"windows,",len(rows),"save ticks,",sum(w["writes"] for w in costs),
          "region writes,",sum(r["slow"] for r in rows),"slow calls,",sum(r["over50"] for r in rows),"slow ticks")


def view(rows,out):
    columns=(*WINDOW,"row","tick","probe","threads","reuse","active","source","age","level_overlap","prefix",
             "prefix_max","compress","metadata","serialize","wall","gc_ms","prior","pending","crossing",
             "events","max_gap","gap_offset","min_half","min_90","markers")
    payload=json.dumps([[r[k] for k in columns] for r in rows],separators=(",",":"))
    template=Path(__file__).with_name("entry_view.html").read_text(encoding="utf8")
    html=template.replace("__COLUMNS__",json.dumps(columns)).replace("__DATA__",payload)
    (out/"entry.html").write_text(html,encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=ROOT/"experiments/31")
    report(p.parse_args().output)
