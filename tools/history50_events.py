"""Clock-local correlations for diagnostic processes. Intervals are half open, in ns."""
from bisect import bisect_right
import csv
import gzip

from history50_runs import check

WAITS={"JavaMonitorEnter","JavaMonitorWait","ThreadSleep","ThreadPark"}
PAUSES={"GCPhasePause","ExecuteVMOperation","SafepointBegin"}
KINDS=WAITS|PAUSES|{"Compilation","Deoptimization","Tick50"}
TEXT={"event","method","compiler","reason","action"}
BOUNDS=(60,284,348,444,508)
NAMES=("prefix","warm1","first","warm2","second")


def load(path):
    with gzip.open(path,"rt",encoding="utf8") as stream:
        events=[{k:v if k in TEXT else int(v) for k,v in row.items()} for row in csv.DictReader(stream)]
    check(all(e["event"] in KINDS and e["duration_ns"]>=0 and e["server"] in (0,1)
              and (e["event"] not in WAITS or (e["server"] and e["duration_ns"]>=100000))
              for e in events),"unexpected event or data loss")
    check(any(e["event"]=="Compilation" and e["success"]==1 for e in events),"missing compilation")
    return sorted(events,key=lambda e:e["start_ns"])


def end(e):
    return e["start_ns"]+e["duration_ns"]


def coverage(lo,hi,spans):
    """Sort and clip before merging so nested VM/GC events do not double count."""
    right=lo
    total=0
    for a,b in sorted(spans):
        left=max(right,a)
        right=max(right,min(hi,b))
        total+=max(0,right-left)
    return total


def category(name):
    if name=="example.line.StonePress$Machine.advance":
        return "advance"
    if name.startswith("example.line.StonePress"):
        return "press"
    if name.startswith("net.minecraft.world.level.SignalGetter.") or name.endswith((".getSignal",".hasNeighborSignal")):
        return "signal"
    if name.startswith("net.minecraft.world.level.block.entity.HopperBlockEntity."):
        return "hopper"
    if name.endswith((".tickBlockEntities","LevelChunk$BoundTickingBlockEntity.tick","LevelChunk$RebindableTickingBlockEntityWrapper.tick")):
        return "dispatch"
    return ""


def stage(age):
    return NAMES[bisect_right(BOUNDS,age)-1] if age>=60 else "startup"


def correlate(job,rows,events):
    spans=[e for e in events if e["event"]=="Tick50"]
    check(len(spans)==len(rows)==544,"tick count")
    starts=[e["start_ns"] for e in spans]
    jit=[]
    compiler={}
    for e in events:
        if e["event"]=="Compilation":
            compiler[e["id"]]=e
    for e in events:
        if e["event"] not in ("Compilation","Deoptimization"):
            continue
        cat=category(e["method"])
        owner=compiler.get(e["id"])
        if not cat and owner and category(owner["method"]):
            cat="inline"
        if not cat:
            continue
        # Attribute a compilation by its completion, not its start. Gaps remain marked.
        ns=end(e)
        idx=bisect_right(starts,ns)-1
        tick=spans[idx]["tick"] if idx>=0 else 0
        within=int(idx>=0 and ns<end(spans[idx]))
        jit.append(dict(job=job,period=stage(tick),tick=tick,inside=within,
                    since_first_ns=ns-starts[0],category=cat,**{k:v for k,v in e.items() if k not in ("tick","start_ns")}))
    waits=[e for e in events if e["event"] in PAUSES|WAITS]
    traces=[]
    for i,(span,row) in enumerate(zip(spans,rows,strict=True)):
        lo,hi=starts[i],end(span)
        age=span["tick"]
        check(age==row["tick"] and span["server"] and lo<hi and
              (not i or end(spans[i-1])<=lo),"span order")
        overlaps=[e for e in waits if e["start_ns"]<hi and end(e)>lo]
        def overlap(kinds):
            return coverage(lo,hi,[(e["start_ns"],end(e)) for e in overlaps if e["event"] in kinds])
        hits=[x for x in jit if x["tick"]==age and x["inside"]]
        traces.append(dict(job=job,tick=age,period=stage(age),wall_ns=row["wall_ns"],span_ns=hi-lo,
                       gc_ns=overlap({"GCPhasePause"}),vm_ns=overlap(PAUSES),wait_ns=overlap(WAITS),
                       union_ns=overlap(PAUSES|WAITS),
                       compiled=sum(x["event"]=="Compilation" and x["success"] for x in hits),
                       deopt=sum(x["event"]=="Deoptimization" and x["server"] for x in hits)))
    return jit,traces


def aggregate(job,jit,traces):
    for name in NAMES:
        rows=[t for t in traces if t["period"]==name]
        local=[e for e in jit if e["period"]==name]
        compiles=[e for e in local if e["event"]=="Compilation" and e["success"]==1]
        deopts=[e for e in local if e["event"]=="Deoptimization" and e["server"]]
        slow=max(rows,key=lambda t:t["wall_ns"])
        yield dict(job=job,period=name,ticks=len(rows),
                   compilations=len(compiles),level4=sum(e["level"]==4 for e in compiles),
                   advance_level4=sum(e["level"]==4 and e["category"]=="advance" for e in compiles),
                   deopts=len(deopts),advance_deopts=sum(e["category"]=="advance" for e in deopts),
                   inside_deopts=sum(t["deopt"] for t in rows),
                   gc_ticks=sum(t["gc_ns"]>0 for t in rows),gc_us=sum(t["gc_ns"] for t in rows)/1000,
                   vm_us=sum(t["vm_ns"] for t in rows)/1000,wait_us=sum(t["wait_ns"] for t in rows)/1000,
                   union_us=sum(t["union_ns"] for t in rows)/1000,max_tick=slow["tick"],
                   max_us=slow["wall_ns"]/1000,overlap_at_max_us=slow["union_ns"]/1000,
                   max_clock_gap_us=max(abs(t["wall_ns"]-t["span_ns"]) for t in rows)/1000)


def analyse(root,data):
    records=[]
    timeline=[]
    summary=[]
    for job,rows in data.items():
        events=load(root/"jfr"/(job+"-events.csv.gz"))
        jit,traces=correlate(job,rows,events)
        records.extend(jit)
        timeline.extend(traces)
        summary.extend(aggregate(job,jit,traces))
    return dict(jit=records,diagnostic=summary,overlap=timeline)
