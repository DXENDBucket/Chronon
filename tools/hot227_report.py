"""Rebuild per-wave allocations and a timestamped host/JFR correlation from the paid #214 replay."""
from bisect import bisect_right
from collections import Counter,defaultdict
import csv
import gzip
import json
from statistics import mean,median

import hot227_runs as d
import cover219_report as r
import scan220_report as scan
from cover219_report import cli,write,read,check

PHASES="engine topology ports publish callback poi encode submit".split()
WAITS=("JavaMonitorEnter","JavaMonitorWait","ThreadSleep")
EVENTS=("Pulse227","Region227","FileWrite","GCPhasePause","SafepointBegin","ThreadPark",
        "Compilation","Deoptimization","ObjectAllocationInNewTLAB","ObjectAllocationOutsideTLAB",*WAITS)


def verify_hot(rows,loop,hot,duals,scans):
    check(len(hot)==len(rows)==len(loop)==768,"length")
    for index,(row,t,v) in enumerate(zip(rows,loop,hot,strict=True)):
        check(v["step"]==index+1 and min(v.values())>=0,"sequence")
        due=index%8==0
        expected=1 if index//8%4 in (1,2) else 2
        check(v["arm"]==(expected if due and duals else 0),"controlled phase")
        check(v["positions"]==(row["probes"] if due and duals else 0) and
              0<=v["miss"]<=v["positions"] and (v["arm"]==2 or v["miss"]==0),"coordinate reads")
        for k in PHASES:
            c,ns,b,m,a,z=(v[k+"_"+s] for s in ("n","ns","bytes","max_ns","max_start","max_end"))
            check(c>0 or ns==b==m==a==z==0,"idle "+k)
            check(z-a==m<=ns<=t["span"] and b<=t["alloc"] and z<=t["span"],"nested "+k)
        check(v["engine_n"]==1 and v["topology_n"]==v["ports_n"]==int(due) and
              v["publish_n"]==int(row["sent"]>0),"wave")
        check(sum(v[k+"_bytes"] for k in ("topology","ports","publish"))<=v["engine_bytes"]<=row["alloc"] and
              sum(v[k+"_ns"] for k in ("topology","ports","publish"))<=v["engine_ns"]<=t["engine"],"engine scope")
        check(v["topology_ns"]>=row["topology"],"topology clock")
        if scans:
            s=scans[index]
            check(v["callback_n"]==s["drained"] and v["callback_ns"]<=t["unload_ns"],"callback")
            check(v["periodic_saved"]==s["saved"] and
                  v["poi_n"]>=s["attempted"] and v["encode_n"]==v["submit_n"] and
                  v["submit_n"]==v["cb_saved"]+v["periodic_saved"],"saves")
        else:
            check(all(not v[k+"_n"] for k in PHASES[4:]),"hooks off")


def one(path,j):
    result=r.one(path,j)
    rows,loop,_,_,cover=result
    profile=(path/(j+"-hot.txt")).read_text(encoding="ascii").splitlines()
    normal=j==d.NORMAL
    switch=str(normal).lower()
    hooks=[]
    scans=[]
    if not j.endswith("U"):
        hooks+=["HOT227 hook aqb","HOT227 hook dwp","SCAN220 aqb trace","SCAN220 aqs trace","SCAN220 measured 768"]
        scans=read(path/(j+"-scan220.csv.gz"))
        scan.validate(scans,cover,loop,False)
    if j[1]=="A": hooks+=["SUBSET223 "+c+" array" for c in ("apz","aqb","aqs")]
    if j[1]=="D": hooks.append("HOT227 size 24 slots 131088")
    check(profile==["difficulty="+("normal" if normal else "peaceful"),"simulation-distance=6",
                    "spawn-animals="+switch,"spawn-monsters="+switch,"view-distance=6",
                    *d.switches(j),*sorted(hooks)],"capture profile")
    hot=read(path/(j+"-hot227.csv.gz"))
    verify_hot(rows,loop,hot,j[1]=="D",scans)
    return result,hot,scans


def timeline(path,j,loop,hot,tables):
    """Intervals retain start and end even for a cross-tick pause. All event
    timestamps are relative to the first pulse's JFR/nanoTime pair."""
    clocks=[t["start"] for t in loop]+[loop[-1]["start"]+loop[-1]["span"]]
    pulses={}
    definitions=Counter()
    jit=Counter()
    events=[defaultdict(list) for _ in loop]
    stacks=Counter()
    with gzip.open(path/(j+"-flight227.csv.gz"),"rt",encoding="ascii") as f:
        for raw in csv.DictReader(f):
            kind=raw["kind"]
            a,b,m,v=(int(raw[k]) for k in ("start_ns","end_ns","main","value"))
            detail=raw["detail"]
            check(kind in EVENTS and a<=b and m in (0,1),"JFR event")
            definitions[kind]+=1
            if kind=="Pulse227":
                if v>=0:
                    stamp=int(detail)
                    check(m and v not in pulses and v<=stamp,"marker")
                    pulses[v]=a-stamp
                continue
            i=bisect_right(clocks,a)-1
            if kind in ("Compilation","Deoptimization") and detail:
                jit[kind,detail]+=1
                tables["compile"].append(dict(job=j,step=i+1 if i>=0 else 0,kind=kind,method=detail,
                                               level=v,start_ns=a,end_ns=b))
            if b<0 or a>=clocks[-1]: continue
            if i>=0:
                if kind.startswith("ObjectAllocation"):
                    check(m==1 and v>0,"alloc sample")
                    stage="host"
                    for k in ("engine","topology","ports","publish","callback"):
                        t=hot[i]
                        if t[k+"_max_start"]<=a-clocks[i]<t[k+"_max_end"]: stage=k
                    stacks[stage,kind,v,detail]+=1
                events[i][kind+"_start"].append((a,b,v,detail))
            if a==b: continue
            end=min(len(loop),bisect_right(clocks,b-1))
            for n in range(max(0,i),end):
                events[n][kind].append((max(clocks[n],a),min(clocks[n+1],b)))
    check(sorted(pulses)==clocks and pulses[0]==0 and definitions["Pulse227"]>=1289,"clock alignment")
    check(definitions["Compilation"] and definitions["ThreadPark"] and stacks,"JFR data")
    for (stage,kind,size,stack),count in sorted(stacks.items()):
        tables["stacks"].append(dict(job=j,stage=stage,event=kind,object_B=size,stack=stack,samples=count))
    tables["clock"].append(dict(job=j,warm=definitions["Pulse227"]-769,frames=len(pulses),
        max_abs_error_ns=max(map(abs,pulses.values())),median_abs_error_ns=median(map(abs,pulses.values())),
        compilations=definitions["Compilation"],deoptimizations=definitions["Deoptimization"],
        cable_compiles=sum(n for (k,s),n in jit.items() if k=="Compilation" and s.endswith(".cable")),
        samples=sum(stacks.values())))
    for i,(t,e,h) in enumerate(zip(loop,events,hot,strict=True)):
        def span(*kinds):
            return r.prev.events.duration(p for k in kinds for p in e[k])
        def started(kind):
            return e[kind+"_start"]
        def overlap(*kinds):
            a,b=t["start"]+h["callback_max_start"],t["start"]+h["callback_max_end"]
            return r.prev.events.duration((max(a,x),min(b,y)) for k in kinds for x,y in e[k] if x<b and y>a)
        yield dict(clock_error_ns=pulses[clocks[i]],gc_ns=span("GCPhasePause"),safepoint_ns=span("SafepointBegin"),
            jit_ns=span("Compilation"),deopts=len(started("Deoptimization")),park_ns=span("ThreadPark"),
            monitor_sleep_ns=span(*WAITS),region_in=len(started("Region227")),
            region_bytes=sum(v for _,_,v,_ in started("Region227")),file_writes=len(started("FileWrite")),
            file_bytes=sum(v for _,_,v,_ in started("FileWrite")),
            file_ns=span("FileWrite"),jd_samples=sum(s.startswith("jd|") and ".cable" in s
            for k in ("ObjectAllocationInNewTLAB","ObjectAllocationOutsideTLAB") for _,_,_,s in started(k)),
            chunk_array_samples=sum(s.startswith("int[]|dwi.a|") and v==16400
            for k in ("ObjectAllocationInNewTLAB","ObjectAllocationOutsideTLAB") for _,_,v,s in started(k)),
            cb_max_gc_ns=overlap("GCPhasePause"),cb_max_jit_ns=overlap("Compilation"),
            cb_max_wait_ns=overlap("ThreadPark",*WAITS))


def prior():
    for number in (220,223):
        path=d.lab.ROOT/f"experiments/{number}/runs"
        files=json.loads((path/"manifest.json").read_text(encoding="utf8"))["files"]
        for n in range(3):
            def records(mode):
                name=str(n)+mode+"U-loop.csv.gz"
                check(d.lab.digest(path/name)==files[name],"prior digest")
                return read(path/name)
            a,b=records("A"),records("B")
            for phase,start,end in (("steady",128,640),("drain",640,768)):
                diffs=[i["alloc"]-j["alloc"] for i,j in zip(a[start:end:8],b[start:end:8],strict=True)]
                yield dict(round=number,pair=n,phase=phase,n=len(diffs),mean_B=mean(diffs),
                           median_B=median(diffs),minus_positions_B=median(diffs)-18816*24)


def bursts(path,j):
    files=json.loads((path/"manifest.json").read_text(encoding="utf8"))["files"]
    def table(k):
        name=j+"-"+k+".csv.gz"
        check(d.lab.digest(path/name)==files[name],"burst digest")
        return read(path/name)
    for l,c,s in zip(table("loop"),table("cover"),table("scan220"),strict=True):
        check(l["step"]==c["step"]==s["step"],"burst clocks")
        if not any(s[k] for k in ("queued","drained","scheduled")): continue
        yield dict(job=j,step=l["step"],work_ns=l["span"]-l["idle"]-l["yield_ns"],
            **{k:l[k] for k in ("unload_ns","cpu","cycles","alloc","task_wait_max","park_ns","idle")},
            **{k:s[k] for k in ("scheduled","queued","drained","checks","attempted","saved")},
            unloading=c["unloading"])


def summary(tables,j,result,hot,scans,events):
    rows,loop,_,_,cover=result
    records=[]
    for i,(p,l,h,e) in enumerate(zip(rows,loop,hot,events,strict=True)):
        s=scans[i] if scans else {}
        v=dict(job=j,step=i+1,phase="warm" if i<128 else "steady" if i<640 else "drain",
               arm=("original","escape","reuse")[h["arm"]] if p["checks"] else "quiet",sent=p["sent"],
               work_ns=l["span"]-l["idle"]-l["yield_ns"],loop_B=l["alloc"],engine_B=h["engine_bytes"],
               topology_B=h["topology_bytes"],ports_B=h["ports_bytes"],publish_B=h["publish_bytes"],
               positions=h["positions"],miss=h["miss"],topology_ns=h["topology_ns"],
               unload_ns=l["unload_ns"],queued=s.get("queued",""),drained=s.get("drained",""),
               save_checks=s.get("checks",""),attempted=s.get("attempted",""),
               **{k:h[k] if scans else "" for k in ("cb_saved","periodic_saved","callback_ns","callback_bytes",
                    "callback_max_ns","callback_max_start","poi_n","poi_ns","encode_n","encode_ns","encode_bytes",
                    "submit_n","submit_ns")},**e)
        records.append(v)
        if p["checks"] or s.get("drained") or h["encode_n"] or e["gc_ns"] or e["region_in"] or v["work_ns"]>50_000_000:
            tables["detail"].append(v)
    for phase in ("warm","steady","drain","all"):
        window=[r for r in records if phase=="all" or r["phase"]==phase]
        for arm in sorted({r["arm"] for r in window}):
            group=[r for r in window if r["arm"]==arm]
            if arm=="quiet": continue
            tables["waves"].append(dict(job=j,phase=phase,arm=arm,n=len(group),
                **{k:median(v[k] for v in group) for k in ("topology_B","ports_B","publish_B","engine_B",
                                                       "loop_B","topology_ns","work_ns")},
                min_B=min(v["topology_B"] for v in group),
                max_B=max(v["topology_B"] for v in group),
                samples=sum(v["jd_samples"] for v in group),miss=sum(v["miss"] for v in group)))
            sizes=Counter(v["topology_B"] for v in group)
            for size,n in sorted(sizes.items()):
                tables["sizes"].append(dict(job=j,phase=phase,arm=arm,topology_B=size,n=n))
        if scans:
            focus=[v for v in window if v["drained"]]
            target=max(window,key=lambda v:v["unload_ns"])
            zero=[v for v in focus if not v["save_checks"]]
            if zero:
                tables["no_scan"].append(dict(job=j,phase=phase,ticks=len(zero),
                    **{k:sum(v[k] for v in zero) for k in ("work_ns","drained","cb_saved","callback_ns",
                        "callback_bytes","unload_ns","poi_n","poi_ns","encode_n","encode_ns","encode_bytes",
                        "submit_n","submit_ns","gc_ns","chunk_array_samples")}))
            tables["unload"].append(dict(job=j,phase=phase,ticks=len(window),active=len(focus),
                **{k:sum(v[k] for v in window) for k in ("drained","save_checks","attempted","cb_saved",
                    "periodic_saved","callback_ns","callback_bytes","unload_ns","poi_n","poi_ns","encode_n",
                    "encode_ns","encode_bytes","submit_n","submit_ns","region_in","region_bytes","file_writes",
                    "file_bytes","file_ns","gc_ns","jit_ns","park_ns","monitor_sleep_ns","chunk_array_samples")},
                worst=target["step"],peak_ns=target["unload_ns"],peak_callback_ns=target["callback_ns"]))


def report(root,out):
    path=root/"runs"
    files=r.names(d.JOBS)
    files.extend(j+s for j in d.JOBS for s in ("-hot.txt","-hot227.csv.gz","-flight227.csv.gz"))
    files.extend(j+"-scan220.csv.gz" for j in d.JOBS if not j.endswith("U"))
    r.metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(r.prev.old.seed(path))
    tables["prior"].extend(prior())
    tables["bursts"].extend(bursts(d.lab.ROOT/"experiments/220/runs","0VT"))
    tables["bursts"].extend(bursts(path,"0BT"))
    for j in d.JOBS:
        result,hot,scans=one(path,j)
        r.summarize(tables,j,result)
        events=list(timeline(path,j,result[1],hot,tables))
        summary(tables,j,result,hot,scans,events)
    by_job={j:[v for v in tables["detail"] if v["job"]==j and v["arm"]!="quiet"] for j in d.JOBS}
    fields=("topology_B","ports_B","publish_B","engine_B","loop_B","topology_ns","work_ns")
    for i in range(96):
        a,b=by_job["0AU"][i],by_job["0BU"][i]
        check(a["step"]==b["step"]==8*i+1,"wave order")
        tables["original"].append(dict(phase=a["phase"],step=a["step"],**{k:a[k]-b[k] for k in fields}))
        wave=by_job["0DU"]
        # Adjacent AB/BA comparisons. Do not match across the empty/active boundary.
        u,v=wave[i],wave[i^1]
        check(u["phase"]==v["phase"] and u["sent"]==v["sent"] and u["arm"]!=v["arm"],"control")
        if u["arm"]=="reuse": continue
        tables["contrast"].append(dict(phase=u["phase"],escape=u["step"],reuse=v["step"],
            **{k:u[k]-v[k] for k in fields},miss=v["miss"]))
    tables["compile"].sort(key=lambda v:(v["job"],v["start_ns"],v["method"]))
    write(tables,out)


if __name__=="__main__":
    cli(report)
