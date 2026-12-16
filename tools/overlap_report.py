"""Experiment 29: pair per-chunk serialization with background job intervals."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import fmean,median
import zipfile

import backlog_audit
import factor_report as base
import overlap_runs as run
from deadline_report import require
from factor_report import read,save
from worker_timeline import Timeline

ORDERS=("0132","2310","3021","1203","1203","3021","2310","0132")
FIELDS=("phase","row","x","z")
WORKER=("queued","start","stop","thread")


def plan(i,p):
    return 0,1,int(ORDERS[i][p])&2


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    require(tuple(meta["forks"])==run.FORKS==(0,4,6,2,2,6,4,0),"fork sequence")
    # Each half is a balanced design; check positions and all directed transitions.
    base.balance(tuple(path for path in ORDERS[:4] for _ in range(2)))
    require(ORDERS[4:]==ORDERS[:4][::-1],"reverse order")
    require(meta["sources"]==run.sources() and meta["flags"]==run.lab.FLAGS,"sources and JVM")
    seed=meta["seed"]
    with zipfile.ZipFile(run.SNAP) as z:
        require(seed==json.loads(z.read("seed.json")),"snapshot")
    require(seed["properties"]==run.t.PROPS and seed["java"]==json.loads(run.t.PREV.read_text())["java"],"runtime")
    require(all(meta["sources"][k]==v for k,v in seed["sources"].items()),"generation sources")
    require(meta["checked"]==[f"1022,{f}" for f in run.FORKS],"reload")
    original=run.q.HERE/"runs"
    prior=json.loads((original/"manifest.json").read_text())
    require(meta["control"]==prior["classes"],"verification classes")
    # The edits above Prep.Prepared move its LineNumberTable. javap -c -p
    # confirms its instructions match the original, despite the digest change.
    changed={f"research/deadlines/{name}.class" for name in
             ("mixin/SerializeClock","Save15","Save15$Write","Prep","Prep$Job","Prep$Prepared","Span29")}
    require(set(meta["classes"])==set(meta["control"])|{"research/deadlines/Span29.class"} and
            {k for k,v in meta["classes"].items() if meta["control"].get(k)!=v}==changed,
            "unexpected instrumentation classes")
    names=["contracts.txt","preflight.csv","prep.csv","other.csv","spans.csv",
           *(f"{k}{p}.csv" for p in range(4) for k in ("ticks","writes"))]
    require(set(meta["files"])=={f"{i}/{n}" for i in range(8) for n in names} and
            all(run.lab.digest(root/n)==v for n,v in meta["files"].items()),"raw file manifest")
    for i in range(8):
        run.previous.check_inputs(root,i)
    for p in range(4):
        name=f"6/writes{p}.csv"
        require(run.lab.digest(original/name)==prior["files"][name],"archive drift")
        a,b=read(original/name),read(root/"0"/f"writes{p}.csv")
        require(len(a)==len(b)==480 and all(x[k]==y[k] for x,y in zip(a,b)
                for k in (*FIELDS,"full","palettes","zlib")),"input drift")

def worker_timeline(spans,writes,window):
    require(len(spans)==len(writes)==480,"trace size")
    jobs=[]
    queued=0
    for s,w in zip(spans,writes):
        require(all(s[k]==w[k] for k in FIELDS),"submission identity")
        if not window["threads"] or w["slot_full"]:
            require(not any(s[k] for k in WORKER),"unexpected background job")
            continue
        q,a,b,worker=(s[k] for k in WORKER)
        require(w["offer_begin"]<=q<=w["offer_end"] and q<=a<b<=w["file_start"] and worker>0,"job bounds")
        queued+=a-q
        jobs.append((a,b,worker))
    require(len(jobs)==window["prep_used"] and len({j[2] for j in jobs})<=window["threads"],"job count")
    require(queued==window["prep_queue"] and sum(b-a for a,b,_ in jobs)==window["prep_encode"],"job sums")
    return Timeline(jobs,2)


def serializer_rows(spans,writes,ts,bs,window):
    workers=worker_timeline(spans,writes,window)
    # Additional comparisons on the single target mailbox. Before-file spans
    # include different work on the native and prepared paths.
    def mailbox(begin,end):
        return Timeline([(w[begin],w[end],0) for w in writes if w[begin]<w[end]],1)
    register=mailbox("offer_begin","offer_end")
    prepare=mailbox("enter","file_start")
    region=mailbox("file_start","file_stop")
    fallback=min((w["offer_end"] for w in writes if w["slot_full"]),default=None)
    records=[]
    for t,b in zip(ts[:12],bs):
        batch=[]
        last=t["save_start"]
        for ordinal in range(40):
            j=t["row"]*40+ordinal
            s,w=spans[j],writes[j]
            a,z=s["begin"],s["end"]
            require(last<=a<z<=w["request"] and s["row"]==t["row"] and min(s["cpu"],s["alloc"])>=0,
                    "serialization order")
            last=w["submit"]
            active,(idle,one,two)=workers.query(a,z)
            require(min(idle,one,two)>=0 and idle+one+two==z-a,"time partition")
            parts={}
            for name,line in (("offer",register),("prepare",prepare),("region",region)):
                at,(_,shared)=line.query(a,z)
                parts[name+"_active"]=at
                parts[name+"_ns"]=shared
            require(sum(parts[k+"_ns"] for k in ("offer","prepare","region"))<=z-a,"mailbox collision")
            batch.append(dict(fork=t["fork"],pair=t["pair"],path=t["path"],tick=t["tick"],ordinal=ordinal,
                              **s,elapsed=z-a,active=active,idle=idle,one=one,two=two,shared=one+two,
                              after_full=int(fallback is not None and a>=fallback),
                              slot_full=w["slot_full"],prior=b["prior"],gc_ms=t["gc_ms"],**parts))
        require(sum(s["elapsed"] for s in batch)==t["serialize"],"serialization sum")
        for k in ("cpu","alloc"):
            require(sum(s[k] for s in batch)<=t[k],"serialization "+k)
        records.extend(batch)
    return records


def measure(root,i):
    spans=read(root/str(i)/"spans.csv")
    require(len(spans)==960,"missing spans")
    for ts,bs,w,bg,skipped in base.common.measure(root,i,plan):
        p=w["phase"]
        path=int(ORDERS[i][p])
        ws=read(root/str(i)/f"writes{p}.csv")
        base.check_mailbox(ws,skipped)
        for r in [*ts,*bs,w,*bg]:
            r.update(pair=i//2,trace=path&1,path=path)
        w["serial"]=w["worker"]+w["offer"]
        require(w["serial"]<=w["elapsed"],"serial cost")
        for b in bs:
            b["serial"]=b["worker"]+b["offer"]
        ss=[s for s in spans if s["phase"]==p]
        require(len(ss)==480*(path&1),"trace plan")
        records=serializer_rows(ss,ws,ts,bs,w) if ss else []
        yield ts,bs,w,bg,records


def match(rows):
    by_key={}
    for r in rows:
        key=(r["pair"],r["phase"],r["row"],r["ordinal"])
        block=by_key.setdefault(key,{})
        require(r["path"] in (1,3) and r["path"] not in block,"duplicate or untraced input")
        block[r["path"]]=r
    result=[]
    for key,block in sorted(by_key.items()):
        require(set(block)=={1,3},"unmatched input")
        a,b=block[1],block[3]
        require(a["fork"]==b["fork"]^1 and all(a[k]==b[k] for k in (*FIELDS,"tick")),"paired position")
        require(a["active"]==a["shared"]==0,"nonempty control")
        changes={"delta_"+k:b[k]-a[k] for k in ("elapsed","cpu","alloc")}
        baseline={"base_"+k:a[k] for k in ("fork","begin","end","elapsed","cpu","alloc","prior","gc_ms",
                                            "offer_active","prepare_active","region_active","offer_ns","prepare_ns","region_ns")}
        result.append({**b,**baseline,**changes,"either_gc":int(bool(a["gc_ms"] or b["gc_ms"])),
                       "exposure":"none" if not b["shared"] else "partial" if b["idle"] else "full"})
    return result


def describe(group,key,value,rows,ticks):
    result=dict(group=group,dimension=key,value=value,samples=len(rows),ticks=ticks)
    if not rows:
        return result
    delta=[r["delta_elapsed"] for r in rows]
    for k in ("elapsed","base_elapsed","delta_elapsed","cpu","base_cpu","alloc","base_alloc","shared",
              "one","two","offer_ns","prepare_ns","region_ns","base_prepare_ns"):
        result["mean_"+k]=round(fmean(r[k] for r in rows),3)
    result.update(median_delta=median(delta),slower=sum(d>0 for d in delta),
                  total=sum(delta),per_tick=round(sum(delta)/ticks,3),
                  per_tick_cpu=round(sum(r["delta_cpu"] for r in rows)/ticks,3),
                  per_tick_alloc=round(sum(r["delta_alloc"] for r in rows)/ticks,3),
                  fraction=round(sum(r["shared"] for r in rows)/sum(r["elapsed"] for r in rows),7))
    return result


def contributions(matched):
    for group in (-1,0,1,2,3):
        rows=matched if group<0 else [r for r in matched if r["pair"]==group]
        ticks=len(rows)//40
        require(ticks==(96 if group<0 else 24),"number of ticks")
        yield describe(group,"all",-1,rows,ticks)
        dimensions={"active":(0,1,2),"exposure":("none","partial","full"),"either_gc":(0,1),
                    "after_full":(0,1),"base_prepare_active":(0,1),"prior_nonempty":(0,1),"first":(0,1)}
        for key,values in dimensions.items():
            groups={v:[] for v in values}
            for r in rows:
                if key=="first":
                    v=int(r["ordinal"]==0)
                elif key=="prior_nonempty":
                    v=int(r["prior"]>0)
                else:
                    v=r[key]
                groups[v].append(r)
            for value,selected in groups.items():
                yield describe(group,key,value,selected,ticks)
        for level in range(3):
            selected=[r for r in rows if r["active"]==level]
            for name,subset in (
                    ("no_gc",[r for r in selected if not r["either_gc"]]),
                    ("no_old",[r for r in selected if not r["prior"]]),
                    ("before_full",[r for r in selected if not r["after_full"]])):
                yield describe(group,name,level,subset,ticks)


def repeat_changes(matched):
    # Each input is seen twice in reverse process order. Comparing the two paired
    # differences retains phase, tick, coordinate and submission rank.
    lookup={}
    for r in matched:
        key=(r["phase"],r["row"],r["ordinal"])
        lookup.setdefault(key,[]).append(r)
    require(len(lookup)==1920,"repeated inputs")
    for peers in lookup.values():
        require(len(peers)==2,"incomplete repeat")
        low,high=sorted(peers,key=lambda r:r["active"])
        require(low["pair"]+high["pair"]==3 and low["fork"]%2!=high["fork"]%2 and
                all(low[k]==high[k] for k in (*FIELDS,"tick")),"repeat order or identity")
        yield dict(phase=low["phase"],tick=low["tick"],ordinal=low["ordinal"],x=low["x"],z=low["z"],
                   low=low["active"],high=high["active"],low_pair=low["pair"],high_pair=high["pair"],
                   delta_low=low["delta_elapsed"],delta_high=high["delta_elapsed"],
                   difference=high["delta_elapsed"]-low["delta_elapsed"],
                   either_gc=int(bool(low["either_gc"] or high["either_gc"])))


def repeat_summary(repeats):
    for i,j in ((0,1),(0,2),(1,2)):
        for direction in ("both","first_higher","last_higher"):
            for omit_gc in (0,1):
                rs=[r for r in repeats if (r["low"],r["high"])==(i,j) and
                    (not omit_gc or not r["either_gc"]) and
                    (direction=="both" or (r["high_pair"]<r["low_pair"])==(direction=="first_higher"))]
                ds=[r["difference"] for r in rs]
                yield dict(low=i,high=j,order=direction,omit_gc=omit_gc,samples=len(ds),
                           mean=round(fmean(ds),3) if ds else None,median=median(ds) if ds else None,
                           positive=sum(d>0 for d in ds))


# For each comparison, the first code is the control. Timing costs for the
# foreground are per tick; elapsed and tail include all 12 batches per window.
PER_TICK=("serialize","metadata","serial","mailbox_cpu","prep_cpu","prep_encode","prep_wait")
OTHER=("mean","cpu","alloc","elapsed","tail","crossings","prep_full","gc_ms","over50")


def comparisons(windows):
    def compare(kind,index,x,y,a,b):
        r=dict(kind=kind,index=index,control=x,treatment=y,windows_per_arm=len(a))
        for k in (*PER_TICK,*OTHER):
            den=12 if k in PER_TICK else 1
            old,new=(fmean(w[k] for w in block)/den for block in (a,b))
            r[k]=round(new-old,3)
        return r
    for kind,n in (("fork",8),("pair",4),("half_phase",8)):
        for i in range(n):
            if kind=="half_phase":
                group=[w for w in windows if w["fork"]//4*4+w["phase"]==i]
            else:
                group=[w for w in windows if w[kind]==i]
            arms=[[w for w in group if w["path"]==k] for k in range(4)]
            require(all(len(g)==(2 if kind=="pair" else 1) for g in arms),"balanced comparison")
            for x,y in ((0,2),(1,3),(0,1),(2,3)):
                a,b=arms[x],arms[y]
                if kind=="pair" and y-x==1:
                    continue  # Distinct phases. Use half_phase for input-matched observation effects.
                if kind!="fork":
                    a,b=(sorted(g,key=lambda w:w["phase"]) for g in (a,b))
                    require(all((u["phase"],u["zlib"])==(v["phase"],v["zlib"]) for u,v in zip(a,b)),
                            "matched window mismatch")
                yield compare(kind,i,x,y,a,b)


def view(matched,out):
    fields=("pair","fork","phase","tick","ordinal","x","z","begin","end","elapsed","base_elapsed",
            "delta_elapsed","alloc","base_alloc","prior","slot_full","gc_ms","base_gc_ms",
            "active","shared","idle","one","two")
    data=[{k:r[k] for k in fields} for r in matched]
    jobs=[]
    for i in range(8):
        rows=[r for r in matched if r["fork"]==i and r["thread"]]
        ids=sorted({r["thread"] for r in rows})
        require(len(ids)<=2,"worker lanes")
        jobs.append([[r["start"],r["stop"],ids.index(r["thread"])] for r in rows])
    template=Path(__file__).with_name("overlap_view.html").read_text(encoding="utf8")
    payload=json.dumps(dict(data=data,jobs=jobs),separators=(",",":"))
    (out/"overlap.html").write_text(template.replace("__DATA__",payload),encoding="utf8",newline="\n")


def report(root,out):
    provenance(root)
    ticks,batches,windows,other,traces=[],[],[],[],[]
    for i in range(8):
        for ts,bs,w,bg,ss in measure(root,i):
            ticks.extend(ts)
            batches.extend(bs)
            windows.append(w)
            other.extend(bg)
            traces.extend(ss)
    require((len(ticks),len(batches),len(traces))==(2304,384,7680),"coverage")
    pressure=backlog_audit.audit(29,root,windows)
    # Materialize before updating the source rows.
    for w,r in zip(windows,list(pressure)):
        w.update({k:r[k] for k in ("count_growth","count_only","rises","max_age_before")})
    totals=base.summary(ticks,windows)
    for s in totals:
        if s["scope"]=="save":
            g=[w for w in windows if w["path"]==s["path"]]
            s.update(count_growth=sum(w["count_growth"] for w in g),count_only=sum(w["count_only"] for w in g),
                     writes=sum(w["writes"] for w in g))
    matched=match(traces)
    groups=list(contributions(matched))
    repeats=list(repeat_changes(matched))
    effects=list(comparisons(windows))
    for e in effects:
        if e["kind"]=="pair" and e["control"]==1:
            g=next(g for g in groups if g["group"]==e["index"] and g["dimension"]=="all")
            require(g["per_tick"]==e["serialize"],"paired time conservation")
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in (("summary",totals),("windows",windows),("ticks",ticks),("batches",batches),
                      ("matched",matched),("groups",groups),("changes",repeats),
                      ("repeats",list(repeat_summary(repeats))),("effects",effects)):
        save(out,name,rows)
    save(out,"other",other,("fork","phase","trace","path","tick","triggered","x","z","request","submit","enter","leave","done"))
    view(matched,out)
    print("Verified",len(ticks),"ticks,",sum(w["writes"] for w in windows),"chunk writes,",len(matched),
          "serialization pairs,",sum(w["prep_full"] for w in windows),"fallbacks,",len(other),"other submissions")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.runs,args.output or args.runs.parent)
