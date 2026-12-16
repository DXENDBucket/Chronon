"""Verify the experiment 33 file timelines and compare matched 12-batch windows."""
import argparse
from bisect import bisect_right
import csv
import json
from pathlib import Path
from statistics import fmean,median
import struct
import tempfile

import duet_runs as run
import sync_report as sync
from sync_report import MS,PERIOD,require,groups,save

N=40
TICKS=12
COMMON=("wall","first","second","outside","lag","response","finish","span","cpu","alloc","late","miss")
BUSY=("service","data","header","region_lag","region_response","region_late","prior","unfinished",
      "region_cpu","region_alloc","overlap","exposed","excess","saved_if_free")


def read(folder,name):
    with (folder/(name+".csv")).open(newline="") as src:
        return [{k:int(v) for k,v in r.items()} for r in csv.DictReader(src)]


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    require(meta["sources"]==run.sources() and meta["input"]==run.sync.fixture(),"source or snapshot")
    require(meta["flags"]==run.FLAGS and meta["seed"]==run.sync.SEED and
            meta["guards"]==sync.GUARD and 'version "21.' in meta["java"].splitlines()[0]
            and meta["javac"].startswith("javac 21."),"runtime or guards")
    expected={"Sync32","Sync32$Input","Sync32$Meter","Sync32$Sample","Sync32$Frame",
              "FrameCheck","FrameCheck$Sink","Duet33","Duet33$Writer","Duet33$Entry"}
    require(set(meta["classes"])=={s+".class" for s in expected},"class set")
    names=[f"{f}/{file}.csv" for f in range(8) for file in ("files","region","batches","windows")]
    require(meta["files"]=={s:run.lab.digest(root/s) for s in names},"raw file hashes")
    require(len(meta["runs"])==8 and len({r["check"] for r in meta["runs"]})==1,"processes")
    for i,r in enumerate(meta["runs"]):
        require(r["fork"]==i and r["order"]==run.order(i) and r["check"].startswith("DUET_OK 20 "),"schedule")
        require(sorted(r["order"][:4])==list("0123"),"warm-up")
        sync.balance(r["order"][4:]*16)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        require(meta["region"]==run.fixture.prepare(tmp=folder),"region fixture")
        plan=[]
        with (folder/"plan").open("rb") as data:
            for i in range(TICKS*N):
                record=struct.unpack(">III",data.read(12))
                plan.append(record)
                data.seek(record[2],1)
        padding=[-((folder/s).stat().st_size)%4096 for s in ("before","after")]
    return plan,padding


def check_region(rows,plan,anchor):
    require(len(rows)==len(plan)==N*TICKS,"region count")
    prev=0
    for i,(r,p) in enumerate(zip(rows,plan,strict=True)):
        require(r["index"]==i and (r["slot"],r["at"],r["bytes"])==p,"payload order")
        require(max(prev,anchor+i//N*PERIOD)<=r["begin"]<=r["data"]<=r["end"],"background clock")
        prev=r["end"]


def costs(t,region,ends,worker):
    i=t["index"]
    due=t["due"]
    part=region[i*N:(i+1)*N]
    a,b=part[0]["begin"],part[-1]["end"]
    service=b-a
    data=sum(r["data"]-r["begin"] for r in part)
    header=sum(r["end"]-r["data"] for r in part)
    overlap=sum(max(0,min(t["end"],r["end"])-max(t["begin"],r["begin"])) for r in region)
    require(0<=overlap<=t["end"]-t["begin"] and 0<data+header<=service,"time budget")
    require(worker["tick"]==i and min(worker["cpu"],worker["alloc"])>=0,"worker counters")
    return dict(service=service,data=data,header=header,region_lag=a-due,region_response=b-due,
                region_late=int(b>due+PERIOD),prior=i*N-bisect_right(ends,due),
                unfinished=(i+1)*N-bisect_right(ends,due+PERIOD),region_cpu=worker["cpu"],
                region_alloc=worker["alloc"],overlap=overlap,exposed=int(overlap>0),
                excess=max(0,t["end"]-b),saved_if_free=max(0,t["end"]-max(b,t["begin"])))


def window(fork,w,arm,info,files,region,worker,plan,padding):
    busy=arm>=2
    require((info["window"],info["arm"],info["padding"])==(w,arm,padding[int(busy)]),"window")
    require(len(files)==TICKS and len(worker)==TICKS*busy and len(region)==TICKS*N*busy,"window size")
    anchor=info["anchor"]
    require(info["setup"]<=info["ready"]==anchor-25*MS and
            0<=min(info[k] for k in ("heap","gc_count","gc_ms")),"setup")
    if busy:
        check_region(region,plan,anchor)
    ends=[r["end"] for r in region]
    prev=anchor
    for i,t in enumerate(files):
        require(tuple(t[k] for k in ("fork","phase","warmup","arm","index","cadence","mode"))==
                (fork,w,int(w<0),arm,i,1,2+arm%2),"sample order")
        require(t["due"]==anchor+i*PERIOD and t["begin"]>=prev,"release or cleanup")
        prev=t["cleaned"]
    require(max(prev,ends[-1] if ends else 0)<=info["joined"]<=info["padded"]<=info["forced"]
            <=info["closed"]<=info["verified"],"drain")
    key=dict(fork=fork,window=w,arm=arm,group=w//4)
    rows=[]
    for i,t in enumerate(files):
        # The old unpacker reserves negative indices for warm-up, here it is the window that is negative.
        s=sync.unpack(dict(t,phase=w+4),1644)
        fg={k:s[k] for k in (*sync.COSTS,"heap","lag","late")}
        bg=costs(t,region,ends,worker[i]) if busy else dict.fromkeys(BUSY)
        response=t["end"]-t["due"]
        finish=max(response,bg["region_response"] or 0)
        rows.append(dict(**key,tick=i,**fg,response=response,**bg,finish=finish,
                         span=finish-(min(fg["lag"],bg["region_lag"]) if busy else fg["lag"]),miss=int(finish>PERIOD)))
    last=anchor+(TICKS-1)*PERIOD
    summary=dict(**key,setup=info["ready"]-info["setup"],completed_files=TICKS,completed_chunks=len(ends),
        peak_prior=max((r["prior"] for r in rows),default=None) if busy else None,
        peak_unfinished=max(r["unfinished"] for r in rows) if busy else None,
        last_unfinished=rows[-1]["unfinished"],miss=sum(r["miss"] for r in rows),
        tail=rows[-1]["finish"],join_tail=info["joined"]-last,pad=info["padded"]-info["joined"],
        force=info["forced"]-info["padded"],close=info["closed"]-info["forced"],
        closed_tail=info["closed"]-last,verify=info["verified"]-info["closed"],
        gc=info["gc_count"],gc_ms=info["gc_ms"],heap=info["heap"])
    return rows,summary


def load(root):
    plan,padding=provenance(root)
    rows,windows=[],[]
    for f in range(8):
        base=root/str(f)
        data=[dict(groups(read(base,name),(key,))) for name,key in
              (("files","phase"),("region","window"),("batches","window"))]
        infos=read(base,"windows")
        require(len(infos)==20,"warmup and formal windows")
        prev=0
        for w,(a,info) in enumerate(zip(run.order(f),infos,strict=True),-4):
            require(prev<=info["setup"],"concurrent windows")
            prev=info["verified"]
            part,summary=window(f,w,int(a),info,*(d.pop((w,),[]) for d in data),plan,padding)
            if w>=0:
                rows.extend(part)
                windows.append(summary)
        require(not any(data),"unexpected raw records")
    return rows,windows


def describe(rows):
    for (arm,),data in groups(rows,("arm",)):
        for f in range(-1,8):
            ts=data if f<0 else [r for r in data if r["fork"]==f]
            n=len(ts)
            require(n==(384 if f<0 else 48),"sample count")
            for k in (*COMMON,"create","open","close","readback","delete","heap",*(BUSY if arm>=2 else ())):
                xs=sorted(r[k] for r in ts)
                def p(q):
                    return xs[(n*q+99)//100-1]
                yield dict(arm=arm,fork=f,metric=k,n=n,mean=round(fmean(xs),4),
                    p50=p(50),p95=p(95),p99=p(99),peak=xs[-1],positive=sum(x>0 for x in xs),
                    ge10=sum(x>=10*MS for x in xs) if k in ("wall","first","second") else None,
                    over50=sum(x>PERIOD for x in xs) if k in ("wall","response","service","region_response","span","finish") else None)


def pair(rows):
    for (fork,g,tick),items in groups(rows,("fork","group","tick")):
        require(sorted(t["arm"] for t in items)==list(range(4)),"unmatched quartet")
        arms=sorted(items,key=lambda t:t["arm"])
        for busy in (0,1):
            a,b=arms[2*busy:2*busy+2]
            result=dict(fork=fork,group=g,tick=tick,busy=busy,base=a["window"],candidate=b["window"],
                        earlier=int(b["window"]<a["window"]))
            result.update({k:b[k]-a[k] for k in COMMON})
            result.update({k:b[k]-a[k] if busy else None for k in BUSY})
            if busy:
                require(result["finish"]==result["region_lag"]+result["service"]+result["excess"],"decomposition")
            yield result


def effects(pairs):
    for (busy,),data in groups(pairs,("busy",)):
        require(len(data)==384 and sum(t["earlier"] for t in data)==192,"pair balance")
        for k in (*COMMON,*(BUSY if busy else ())):
            values=[t[k] for t in data]
            per=[fmean(t[k] for t in subset) for _,subset in groups(data,("fork",))]
            excluded=[fmean(t[k] for t in data if t["fork"]!=f) for f in range(8)]
            by_order=[fmean(t[k] for t in data if t["earlier"]==i) for i in (0,1)]
            yield dict(busy=busy,metric=k,n=len(data),negative=sum(x<0 for x in values),
                mean=round(fmean(values),4),median=median(values),lower_forks=sum(x<0 for x in per),
                low=round(min(per),4),high=round(max(per),4),
                drop_low=round(min(excluded),4),drop_high=round(max(excluded),4),
                base_first=round(by_order[0],4),candidate_first=round(by_order[1],4))


def longest(source,fork,window,tick,arm,start,stop,parts,prior):
    require(len(parts)==80 and all(a<=b for a,b in parts),"paired stages")
    i=max(range(80),key=lambda j:parts[j][1]-parts[j][0])
    a,b=parts[i]
    overlap=max(0,min(b,stop)-max(a,start))
    return dict(source=source,fork=fork,window=window,tick=tick,arm=arm,first=stop-start,
                slow=int(stop-start>=10*MS),chunk=i//2,stage="header" if i%2 else "data",
                longest=b-a,begin_offset=a-start,end_offset=b-stop,overlap=overlap,
                contained=int(b>a and start<=a and b<=stop),
                any_overlap=int(any(x<stop and y>start and x<y for x,y in parts)),
                prior_overlap=int(any(x<stop and y>start and x<y for x,y in prior)),
                first_region=min(x for x,y in parts)-start,last_region=max(y for x,y in parts)-stop,
                overlap_share=round(overlap/(stop-start),8) if stop>start else None)


def replay_stages(root):
    for f in range(8):
        base=root/str(f)
        batches={}
        for r in read(base,"region"):
            if r["window"]>=0:
                parts=batches.setdefault((r["window"],r["index"]//N),[])
                parts.extend([(r["begin"],r["data"]),(r["data"],r["end"])])
        for t in read(base,"files"):
            if not t["warmup"] and t["arm"]>=2:
                w,i=t["phase"],t["index"]
                prev=(part for j in range(i) for part in batches[w,j])
                yield longest("replay",f,w,i,t["arm"],t["first_start"],t["first_end"],batches[w,i],prev)


def host_stages():
    # Same 40 chunk IDs per batch, using the original JFR pairs for both clocks.
    import file_report as host
    root=host.q.EXP/"runs"
    host.provenance(root)
    for f,observed in enumerate(host.OBS):
        if not observed:
            continue
        windows=list(host.measure(root,f))
        details,_=host.inspect(root,f,windows)
        _,events,*_=host.recording(root/str(f),f,windows[0][0][0]["begin"],windows[-1][0][-1]["finish"])
        ref,_=run.fixture.trace()
        for ts,_,w,_,ws in windows:
            phase=w["phase"]
            require(all((r["row"],r["x"],r["z"])==tuple(int(s[k]) for k in ("row","x","z"))
                        for r,s in zip(ws,ref,strict=True)),"host order")
            files=[e for e in events if e["event"]==host.WRITE and ts[0]["begin"]<=e["begin"]<ts[-1]["finish"]]
            levels=[e for e in files if e["target"]=="level"]
            pairs,_=host.target_files(ws,[e for e in files if e["target"]=="region"])
            for i in range(TICKS):
                t=levels[2*i]
                require(t["duration"]==details[phase*TICKS+i]["write1"],"host primary write")
                parts=[host.span(e) for pair in pairs[i*N:(i+1)*N] for e in pair]
                prev=(host.span(e) for pair in pairs[:i*N] for e in pair)
                yield longest("server26",f,phase,i,None,t["begin"],t["end"],parts,prev)


def report(root,out):
    rows,windows=load(root)
    pairs=list(pair(rows))
    require((len(rows),len(windows),len(pairs))==(1536,128,768),"coverage")
    print("8 JVMs, 128 measured windows,",len(rows),"files,",sum(w["completed_chunks"] for w in windows),
          "chunks,",sum(r["miss"] for r in rows),"missed deadlines")
    out.mkdir(exist_ok=True,parents=True)
    for name,data in (("trials",rows),("windows",windows),("summary",describe(rows)),
                      ("pairs",pairs),("effects",effects(pairs))):
        save(out,name,list(data))
    stages=[*replay_stages(root),*host_stages()]
    require(len(stages)==960,"cross-check coverage")
    save(out,"stages",stages)
    view(rows,out)


def view(rows,out):
    keys=("fork","window","arm","group","tick","lag","wall","first","second","response","region_lag",
          "service","region_response","finish","span","overlap","unfinished","excess","saved_if_free")
    payload=json.dumps([[r[k] for k in keys] for r in rows],separators=(",",":"))
    template=Path(__file__).with_name("duet_view.html").read_text(encoding="utf8")
    text=template.replace("__COLS__",json.dumps(keys)).replace("__ROWS__",payload)
    (out/"duet.html").write_text(text,encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.root,args.output or args.root)
