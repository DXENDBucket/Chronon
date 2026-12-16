"""Validate experiment 34 and bound deadlines for an ordered single-server queue."""
import argparse
from bisect import bisect_right
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import fmean,median

import duet_report as duet
import file_report
import lanes_report
import release_runs as run
import sync_report as sync
from sync_report import MS,PERIOD,require,save,groups

N=40
TICKS=12
METRICS=("wall","first","second","response","finish","prior","unfinished","work","pack","io",
         "miss","late","floor_miss","old_slow","region_response","handoff")
CONTRASTS=((0,1),(2,3),(4,5),(6,7),(0,2),(1,3),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7))


def audit_host():
    # Both source experiments used 40 ordered positions per tick, but only one
    # recorded worker intervals. An empty span is not a zero-time compressor.
    historical=[]
    for h in duet.host_stages():
        i,p=h["fork"],h["window"]
        _,reuse,threads=file_report.plan(i,p)
        historical.append(dict(fork=i,phase=p,tick=h["tick"],threads=threads,reuse=reuse,first=h["first"],
            slow=h["slow"],overlap=h["any_overlap"],prior_overlap=h["prior_overlap"],
            first_region=h["first_region"],old_slow=int(h["slow"] and h["prior_overlap"]
                                                       and h["first_region"]>=h["first"])))
    require(len(historical)==192,"trace count")
    root=run.lab.ROOT/"experiments/30/runs"
    lanes_report.provenance(root)
    coverage=[]
    for f,s in enumerate(lanes_report.ORDERS):
        base=root/str(f)
        spans=duet.read(base,"spans")
        require(len(spans)==1920,"span count")
        for p,mode in enumerate(s):
            with (base/f"writes{p}.csv").open() as stream:
                writes=list(csv.DictReader(stream))
            jobs=spans[p*480:(p+1)*480]
            for a,b in zip(jobs,writes,strict=True):
                require(a["phase"]==p and all(a[k]==int(b[k]) for k in ("phase","row","x","z")),"span ID")
                if mode=="0" or int(b["slot_full"]):
                    require(not any(a[k] for k in ("queued","start","stop","thread")),"unexpected worker")
                else:
                    require(int(b["request"])<=int(b["offer_begin"])<=a["queued"]<=a["start"]<=a["stop"]
                            <=int(b["file_start"]) and a["thread"]>0,"worker timing")
            coverage.append(dict(fork=f,phase=p,threads=int(mode),count=len(jobs),
                worker_stop=sum(a["stop"]>0 for a in jobs),fallback=sum(int(w["slot_full"]) for w in writes)))
    return historical,coverage


def check_order(plans):
    require(len(plans)==8 and all(len(p)==24 for p in plans),"design")
    for part in range(3):
        rows=[p[8*part:8*part+8] for p in plans]
        require(all(sorted(s)==list("01234567") for s in [*rows,*zip(*rows)]),"position balance")
        edges=Counter((a,b) for s in rows for a,b in zip(s,s[1:]))
        require(edges=={(a,b):1 for a in "01234567" for b in "01234567" if a!=b},"transition balance")
    require(all(all(int(x)^int(y)==1 for x,y in zip(p[8:16],p[16:])) for p in plans),"pair balance")


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    require(meta["sources"]==run.sources() and meta["input"]==run.sync.fixture(),"source or snapshot")
    require(meta["region"]==run.fixture.prepare() and meta["times"]==run.fixture.sha(run.schedule()),"fixture")
    require(meta["guards"]==sync.GUARD and meta["flags"]==run.FLAGS and meta["seed"]==run.SEED
            and 'version "21.' in meta["java"].splitlines()[0] and meta["javac"].startswith("javac 21."),"JVM")
    original_libs=json.loads(lanes_report.run.t.PREV.read_text())["libraries"]
    expected={k:v for k,v in original_libs.items() if k.endswith(".jar")
              and not k.endswith(("-unpacked.jar","-slim.jar"))}
    require(meta["libraries"]==expected,"library digests")
    original=json.loads((run.base.EXP/"runs/manifest.json").read_text())
    require(set(meta["classes"])==set(original["classes"])|{
        "Release34"+s+".class" for s in ("","$Chunk","$Input","$Writer")}
        and all(meta["classes"][k]==v for k,v in original["classes"].items()),"inherited classes")
    files=[f"{i}/{k}.csv" for i in range(8) for k in ("windows","files","region","batches")]
    require(meta["files"]=={k:run.lab.digest(root/k) for k in files},"raw hashes")
    check_order([r["order"] for r in meta["runs"]])
    require(len({r["check"] for r in meta["runs"]})==1,"mixed volumes")
    for i,r in enumerate(meta["runs"]):
        require(r["fork"]==i and r["order"]==run.order(i) and r["check"].startswith("RELEASE_OK 24 "),"schedule")


def earliest(releases,work):
    """Finish and latest binding suffix, including ties with a prior prefix."""
    finish=0
    start=0
    for i,(release,cost) in enumerate(zip(releases,work,strict=True)):
        require(release>=0 and cost>=0,"negative queue input")
        if release>=finish:
            start=i
        finish=max(finish,release)+cost
        yield finish,start


def exposure(t,region,j):
    a,b=t["first_start"],t["first_end"]
    def overlaps(r):
        return max(0,min(b,r["end"])-max(a,r["packed"]))
    old=sum(overlaps(r) for r in region[:j*N])
    same=sum(overlaps(r) for r in region[j*N:(j+1)*N])
    require(0<=old+same<=b-a,"overlap")
    return dict(old_io=old,same_io=same,old_slow=int(b-a>=10*MS and old>0 and b<=region[j*N]["packed"]))


def backlog(ends,batch,at):
    return max(0,batch*N-bisect_right(ends,at))


def timeline(region,anchor,clock,stagger):
    releases=[]
    burst=[]
    work=[]
    prev=anchor
    for i,r in enumerate(region):
        t=i//N
        due=anchor+t*PERIOD
        requests=clock[t][1]
        burst.append(due+requests[0])
        releases.append(due+requests[i%N if stagger else 0])
        require(r["index"]==i and r["release"]==releases[-1],"release")
        require(max(prev,r["release"])<=r["begin"]<=r["packed"]<=r["data"]<=r["end"],"serial order")
        work.append(r["end"]-r["begin"])
        prev=r["end"]
    return list(earliest(releases,work)),list(earliest(burst,work))


def window(f,w,arm,info,files,region,batches,clock):
    stagger=bool(arm&2)
    require((info["window"],info["arm"],info["padding"])==(w,arm,2265),"window ID")
    require(len(files)==len(batches)==TICKS and len(region)==TICKS*N,"window coverage")
    anchor=info["anchor"]
    require(info["setup"]<=info["ready"]==anchor-25*MS,"anchor")
    floors,burst=timeline(region,anchor,clock,stagger)
    ends=[r["end"] for r in region]
    rows=[]
    key=dict(fork=f,window=w,arm=arm,group=w//8)
    last=anchor
    for j,(t,c) in enumerate(zip(files,batches,strict=True)):
        due=anchor+j*PERIOD
        require(tuple(t[k] for k in ("fork","phase","warmup","arm","index","cadence","mode"))==
                (f,w,int(w<0),arm,j,1,2+arm%2),"file ID")
        require(t["due"]==due+clock[j][0] and last<=t["begin"],"metadata schedule")
        last=t["cleaned"]
        s=sync.unpack(dict(t,phase=w+8),1644)
        require(c["tick"]==j and min(v for k,v in c.items() if k!="window")>=0
                and c["cpu"]>=c["wait_cpu"],"worker counters")
        part=region[N*j:N*(j+1)]
        a,b=part[0],part[-1]
        lo,idx=floors[N*(j+1)-1]
        fast=burst[N*(j+1)-1][0]
        require(fast<=lo<=b["end"],"ordered bound")
        pack=sum(r["packed"]-r["begin"] for r in part)
        io=sum(r["end"]-r["packed"] for r in part)
        nxt=region[(j+1)*N]["release"] if j+1<TICKS else None
        response=t["end"]-due
        reg=b["end"]-due
        finish=max(response,reg)
        fg={k:s[k] for k in ("wall","cpu","alloc","heap","first","second","lag","open","close","readback","delete")}
        rows.append(dict(**key,tick=j,**fg,**exposure(t,region,j),level_offset=t["due"]-due,
            response=response,level_late=int(response>PERIOD),first_release=a["release"]-due,
            last_release=b["release"]-due,start=a["begin"]-due,queue=a["begin"]-a["release"],
            start_slip=a["begin"]-max(a["release"],ends[N*j-1] if j else anchor),
            pack=pack,io=io,work=io+pack,region_response=reg,finish=finish,
            prior=backlog(ends,j,due),unfinished=backlog(ends,j+1,due+PERIOD),
            handoff=int(b["end"]>nxt) if nxt is not None else None,
            late=int(reg>PERIOD),miss=int(finish>PERIOD),floor=lo-due,floor_miss=int(lo-due>PERIOD),
            burst_floor=fast-due,burst_miss=int(fast-due>PERIOD),binding=idx,
            worker_cpu=c["cpu"]-c["wait_cpu"],worker_alloc=c["alloc"],
            wait=c["wait_ns"],wait_cpu=c["wait_cpu"],level_wait=c["level_wait"],level_wait_cpu=c["level_wait_cpu"]))
    require(max(last,ends[-1])<=info["joined"]<=info["padded"]<=info["forced"]<=info["closed"]
            <=info["verified"],"drain")
    last_due=anchor+11*PERIOD
    summary=dict(**key,files=len(files),chunks=len(region),peak=max(t["unfinished"] for t in rows),
        last_pending=rows[-1]["unfinished"],tail=rows[-1]["finish"],join_tail=info["joined"]-last_due,
        pad=info["padded"]-info["joined"],force=info["forced"]-info["padded"],
        close=info["closed"]-info["forced"],closed_tail=info["closed"]-last_due,
        verify=info["verified"]-info["closed"],gc=info["gc_count"],gc_ms=info["gc_ms"],heap=info["heap"])
    return rows,summary


def load(root):
    provenance(root)
    clock=run.clock()
    rows,windows=[],[]
    for f in range(8):
        base=root/str(f)
        tables=[dict(groups(duet.read(base,name),(key,))) for name,key in
                (("files","phase"),("region","window"),("batches","window"))]
        infos=duet.read(base,"windows")
        require(len(infos)==24,"window count")
        prev=0
        for w,(arm,info) in enumerate(zip(run.order(f),infos,strict=True),-8):
            require(prev<=info["setup"],"overlapping windows")
            prev=info["verified"]
            items,stats=window(f,w,int(arm),info,*(d.pop((w,),[]) for d in tables),clock)
            if w>=0:
                rows.extend(items)
                windows.append(stats)
        require(not any(tables),"orphan data")
    return rows,windows


def serial_host(historical):
    # No precompression. Compare service intervals, never use recorded file_start as arrival.
    for f,observed in enumerate(file_report.OBS):
        if not observed:
            continue
        for p in range(4):
            _,reuse,threads=file_report.plan(f,p)
            if threads:
                continue
            folder=run.HOST/str(f)
            with (folder/f"writes{p}.csv").open() as src:
                jobs=[{k:int(v) for k,v in r.items() if k not in ("full","palettes")} for r in csv.DictReader(src)]
            ts=duet.read(folder,f"ticks{p}")
            require(len(jobs)==N*TICKS and all(a["leave"]<=b["enter"] for a,b in zip(jobs,jobs[1:])),"serial host")
            work=[r["leave"]-r["enter"] for r in jobs]
            orig=[r["request"] for r in jobs]
            paced=[r["row"]*PERIOD+r["request"]-ts[r["row"]]["begin"] for r in jobs]
            lo=list(earliest(orig,work))
            fixed=list(earliest(paced,work))
            for i in range(TICKS):
                a,b=i*N,(i+1)*N
                part=jobs[a:b]
                h=next(r for r in historical if (r["fork"],r["phase"],r["tick"])==(f,p,i))
                pre=sum(r["file_start"]-r["enter"] for r in part)
                io=sum(r["file_stop"]-r["file_start"] for r in part)
                post=sum(r["leave"]-r["file_stop"] for r in part)
                budget=pre+io+post
                used=jobs[b-1]["leave"]-max(jobs[a]["request"],jobs[a-1]["leave"] if a else 0)
                begin=ts[i]["begin"]
                actual=jobs[b-1]["leave"]-begin
                floor=lo[b-1][0]-begin
                const=fixed[b-1][0]-i*PERIOD
                require(used>=budget and actual>=floor,"host budget")
                yield dict(fork=f,phase=p,reuse=reuse,tick=i,pre=pre,io=io,post=post,work=budget,
                    other=used-budget,actual=actual,floor=floor,fixed=const,late=int(actual>PERIOD),
                    fixed_miss=int(const>PERIOD),old_slow=h["old_slow"])


def describe(rows):
    for (arm,),items in groups(rows,("arm",)):
        for f in [-1,*range(8)]:
            g=items if f<0 else [t for t in items if t["fork"]==f]
            require(len(g)==(192 if f<0 else 24),"sample count")
            info=dict(arm=arm,fork=f,n=len(g),handoffs=sum(r["handoff"] or 0 for r in g),
                      slow=sum(t["first"]>=10*MS for t in g),over50=sum(t["wall"]>PERIOD for t in g),
                      old_overlap=sum(t["old_io"]>0 for t in g),heap_peak=max(t["heap"] for t in g))
            for k in ("miss","late","floor_miss","burst_miss","level_late","old_slow"):
                info[k]=sum(t[k] for t in g)
            for k in ("wall","response","first","second","lag","pack","io","work","region_response","finish",
                      "prior","unfinished","start_slip","worker_cpu","worker_alloc","cpu","alloc","wait","wait_cpu",
                      "level_wait","level_wait_cpu","floor","burst_floor"):
                values=sorted(t[k] for t in g)
                info[k]=round(fmean(values),4)
                if k in ("wall","work","region_response","finish","start_slip","lag","unfinished"):
                    for p in (50,95,99,100):
                        info[k+"_p"+str(p)]=values[(len(g)*p+99)//100-1]
            yield info


def pair(rows):
    for (f,g,i),items in groups(rows,("fork","group","tick")):
        arms=sorted(items,key=lambda r:r["arm"])
        require([r["arm"] for r in arms]==list(range(8)),"missing pair")
        for x,y in CONTRASTS:
            a,b=arms[x],arms[y]
            delta=dict(fork=f,group=g,tick=i,base=x,candidate=y,earlier=int(b["window"]<a["window"]))
            for k in METRICS:
                delta[k]=b[k]-a[k] if a[k] is not None else None
            yield delta


def effects(pairs):
    for (x,y),items in groups(pairs,("base","candidate")):
        require(len(items)==192 and sum(r["earlier"] for r in items)==96,"balanced comparisons")
        for k in METRICS:
            g=[r for r in items if r[k] is not None]
            per=[fmean(t[k] for t in sub) for _,sub in groups(g,("fork",))]
            drop=[fmean(t[k] for t in g if t["fork"]!=f) for f in range(8)]
            values=[t[k] for t in g]
            yield dict(base=x,candidate=y,metric=k,n=len(g),negative=sum(x<0 for x in values),
                mean=round(fmean(values),5),median=median(values),lower_forks=sum(x<0 for x in per),
                low=round(min(per),5),high=round(max(per),5),drop_low=round(min(drop),5),drop_high=round(max(drop),5),
                base_first=round(fmean(t[k] for t in g if not t["earlier"]),5),
                candidate_first=round(fmean(t[k] for t in g if t["earlier"]),5))


def cuts(releases,before,io,after,batch=N,period=PERIOD):
    """Exact ppm of uniform time removal required by each cumulative FIFO deadline.

    Return 1_000_001 if even complete removal would be insufficient. Each
    requirement is independent, take the maximum to satisfy several deadlines.
    """
    require(len(releases)==len(before)==len(io)==len(after) and len(io)%batch==0,"cut inputs")
    for last in range(batch-1,len(io),batch):
        deadline=(last//batch+1)*period
        c=d=other=0
        needed=[0,0]
        witnesses=[None,None]
        for k in range(last,-1,-1):
            c+=before[k]
            d+=io[k]
            other+=after[k]
            excess=releases[k]+c+d+other-deadline
            if excess<=0:
                continue
            for j,part in enumerate((c,d)):
                ppm=1_000_001 if part<excess else (excess*1_000_000+part-1)//part
                if ppm>needed[j]:
                    needed[j]=ppm
                    witnesses[j]=k
        yield dict(tick=last//batch,pre_ppm=needed[0],io_ppm=needed[1],
                   pre_from=witnesses[0],io_from=witnesses[1])


def budget(root,rows,serial):
    current=None
    for (f,w),items in groups(rows,("fork","window")):
        if items[0]["arm"]<4:
            continue
        if f!=current:
            by_window=dict(groups(duet.read(root/str(f),"region"),("window",)))
            current=f
        part=by_window[w,]
        anchor=part[0]["release"]-items[0]["first_release"]
        bounds=cuts([t["release"]-anchor for t in part],[t["packed"]-t["begin"] for t in part],
                    [t["end"]-t["packed"] for t in part],[0]*len(part))
        for t,b in zip(items,bounds,strict=True):
            require(t["tick"]==b["tick"] and (b["pre_ppm"]>0)==(b["io_ppm"]>0)==bool(t["floor_miss"]),"replay bound")
            yield dict(source="replay",fork=f,window=w,arm=t["arm"],**b)
    for (f,p),items in groups(serial,("fork","phase")):
        folder=run.HOST/str(f)
        with (folder/f"writes{p}.csv").open() as src:
            part=[{k:int(v) for k,v in r.items() if k not in ("full","palettes")} for r in csv.DictReader(src)]
        ticks=duet.read(folder,f"ticks{p}")
        bounds=cuts([r["row"]*PERIOD+r["request"]-ticks[r["row"]]["begin"] for r in part],
                    [r["file_start"]-r["enter"] for r in part],[r["file_stop"]-r["file_start"] for r in part],
                    [r["leave"]-r["file_stop"] for r in part])
        for t,b in zip(items,bounds,strict=True):
            require(t["tick"]==b["tick"] and (b["pre_ppm"]>0)==(b["io_ppm"]>0)==bool(t["fixed_miss"]),"host bound")
            yield dict(source="server26",fork=f,window=p,arm=None,**b)


def report(root,out):
    historical,coverage=audit_host()
    serial=list(serial_host(historical))
    rows,windows=load(root)
    pairs=list(pair(rows))
    bounds=list(budget(root,rows,serial))
    require(len(bounds)==864,"budget count")
    require((len(rows),len(windows),len(pairs),len(serial))==(1536,128,2304,96),"coverage")
    out.mkdir(parents=True,exist_ok=True)
    for name,data in (("trials",rows),("windows",windows),("summary",describe(rows)),("pairs",pairs),
                      ("effects",effects(pairs)),("host",historical),("workers",coverage),("serial",serial),
                      ("budget",bounds)):
        save(out,name,list(data))
    print("Verified 192 JFR saves, 24 worker windows, 8 JVMs, 1536 timed files, 61440 timed chunks")
    view(rows,bounds,out)


def view(rows,bounds,out):
    keys=("fork","arm","group","window","tick","wall","first","response","level_offset","pack","io",
          "work","region_response","floor","unfinished","prior","old_io","old_slow","first_release","last_release")
    payload=json.dumps([[r[k] for k in keys] for r in rows],separators=(",",":"))
    template=Path(__file__).with_name("release_view.html").read_text(encoding="utf8")
    text=template.replace("__COLS__",json.dumps(keys)).replace("__ROWS__",payload)
    text=text.replace("__CUTS__",json.dumps([[r["arm"],r["pre_ppm"],r["io_ppm"]] for r in bounds],separators=(",",":")))
    (out/"release.html").write_text(text,encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.root,args.output or args.root)
