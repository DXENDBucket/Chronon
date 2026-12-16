"""Experiment 36. Validate matched positional writes, report timing and paired effects."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import fmean,median

import region_runs as run
import release_report as ref
import stages_report as host
from release_report import MS,PERIOD,require,groups,save
from stages_report import describe

FORKS=6
TICKS=12
N=40
STAGES=("pre","data","between","head","post","outside","channels")
METRICS=("work","response","wait","queue","late","finish","miss","metadata","worker_cpu","worker_alloc",
         "level_cpu","level_alloc","heap","unfinished","worst","slack")
PAIRS=((0,1),(1,2),(0,2),(3,4),(4,5),(3,5),(0,3),(1,4),(2,5))
GUARDS=("NONE","BEFORE_DATA","BEFORE_HEAD","AFTER_DATA","AFTER_HEAD","ZERO_DATA","ZERO_HEAD","NONE")


def contracts(rows):
    require(len(rows)==24,"failure count")
    for i,x in enumerate(rows):
        mode,case=divmod(i,8)
        # Expected (data complete, new pointer published) after one isolated operation.
        contents=((1,1),(0,0),(1,0),(1,0),(1,1),(0,int(mode==2)),(1,0),(1,1))
        def yes(k):
            require(x[k] in ("true","false"),k)
            return x[k]=="true"
        require((int(x["mode"]),x["fault"],yes("blocked"))==(mode,GUARDS[case],case==7),"fault order")
        require((yes("data"),yes("published"))==contents[case],"publication")
        success=case==0 or (mode==0 and case==7) or (mode==2 and case in (5,6))
        require((x["outcome"]=="ok")==success and
                yes("external")==bool(mode==0 or not success),"cleanup or result")
        require(int(x["calls"])==(1 if case in (1,3) or (case==5 and mode!=2) else 2),"call count")


def balance(plans):
    require(len(plans)==FORKS and all(len(s)==18 for s in plans),"design size")
    for k in range(0,18,6):
        sub=[s[k:k+6] for s in plans]
        require(all(sorted(s)==list("012345") for s in [*sub,*zip(*sub)]),"order balance")
        edges=Counter((a,b) for s in sub for a,b in zip(s,s[1:]))
        require(len(edges)==30 and max(edges.values())==1,"predecessor balance")
    require(all((int(a)+3)%6==int(b) for s in plans for a,b in zip(s[6:12],s[12:])),"observer swap")


def provenance(root):
    meta=json.loads((root/"manifest.json").read_text())
    prior=run.ref.EXP/"runs"
    ref.provenance(prior)
    m=json.loads((prior/"manifest.json").read_text())
    require(meta["sources"]==run.sources() and meta["seed"]==run.SEED and
            all(meta[k]==m[k] for k in ("flags","times","input","region","libraries","java","javac")),"sources")
    additions={"Channel36","Channel36$Fault","RegionCheck","Region36","Region36$Plan","Region36$Store","Region36$Writer"}
    require(m["classes"].items()<=meta["classes"].items() and
            meta["classes"].keys()-m["classes"].keys()=={k+".class" for k in additions},"bytecode")
    names=["guards.csv",*(f"{i}/{k}.csv" for i in range(FORKS) for k in ("files","windows","region","batches"))]
    require(meta["files"]=={k:run.lab.digest(root/k) for k in names},"raw data")
    require(meta["guards"]=="REGION_CHECK 1440 24","readback")
    with (root/"guards.csv").open() as src:
        contracts(list(csv.DictReader(src)))
    balance([r["order"] for r in meta["runs"]])
    require(len({r["check"] for r in meta["runs"]})==1,"heap or filesystem")
    for i,r in enumerate(meta["runs"]):
        require(r["fork"]==i and r["order"]==run.order(i) and r["check"].startswith("REGION_OK 18 "),"fork")
    return meta


def split(r,on):
    a,b=r["start"],r["end"]
    k,l,m,n=(r[u] for u in ("data_begin","data_end","head_begin","head_end"))
    require(r["release"]<=a<=b,"service")
    if not on:
        require(k==l==m==n==0,"unexpected timing")
        return {}
    require(a<=k<=l<=m<=n<=b,"channel order")
    return dict(pre=k-a,data=l-k,between=m-l,head=n-m,post=b-n,
                outside=k-a+m-l+b-n,channels=l-k+n-m)


def window(f,w,arm,info,files,region,batches,clock,packed):
    require((info["window"],info["arm"],info["length"],info["padding"],info["calls"])==
            (w,arm,7931687,2265,960 if arm>=3 else 0),"window identity")
    anchor=info["anchor"]
    require(info["setup"]<=info["ready"]==anchor-25*MS and info["epoch0"]>0,"anchor")
    require(len(files)==len(batches)==TICKS and len(region)==N*TICKS,"coverage")
    last=anchor
    stages=[]
    for i,r in enumerate(region):
        j,pos=divmod(i,N)
        due=anchor+j*PERIOD+clock[j][1][pos]
        require(r["index"]==i and r["release"]==due and last<=r["start"] and
                info["epoch0"]<=r["stamp"]<=info["epoch1"],"release, order or stamp")
        stages.append(split(r,arm>=3))
        last=r["end"]
    rows=[]
    last_meta=anchor
    key=dict(fork=f,window=w,block=w//6,arm=arm)
    ends=[r["end"] for r in region]
    for t,(s,c) in enumerate(zip(files,batches,strict=True)):
        tick=anchor+t*PERIOD
        require(tuple(s[k] for k in ("fork","phase","arm","mode","warmup","index","cadence"))==
                (f,w,arm,2,int(w<0),t,1),"metadata ID")
        require(s["due"]==tick+clock[t][0] and last_meta<=s["begin"],"metadata release")
        level=ref.sync.unpack(dict(s,phase=w+6),packed)
        last_meta=s["cleaned"]
        require(c["tick"]==t and min(v for k,v in c.items() if k!="window")>=0 and
                c["cpu"]>=c["wait_cpu"],"worker counters")
        lo,hi=t*N,(t+1)*N
        jobs=region[lo:hi]
        work=[r["end"]-r["start"] for r in jobs]
        end=ends[hi-1]
        slack=end-max(ends[lo-1] if lo else anchor,jobs[0]["release"])-sum(work)
        require(slack>=0,"ordered service")
        response=end-tick
        finish=max(response,s["end"]-tick)
        nxt=region[hi]["release"] if hi<len(region) else None
        item=dict(**key,tick=t,work=sum(work),worst=max(work),metadata=level["wall"],
                  first=level["first"],second=level["second"],level_end=s["end"]-tick,response=response,
                  late=int(response>PERIOD),finish=finish,miss=int(finish>PERIOD),slack=slack,
                  queue=max(r["start"]-r["release"] for r in jobs),wait=c["wait_ns"],
                  worker_cpu=c["cpu"]-c["wait_cpu"],worker_alloc=c["alloc"],
                  level_cpu=s["cpu"],level_alloc=s["alloc"],heap=s["heap"],
                  level_wait=c["level_wait"],level_wait_cpu=c["level_wait_cpu"],
                  prior=ref.backlog(ends,t,tick),unfinished=ref.backlog(ends,t+1,tick+PERIOD),
                  handoff=int(end>nxt) if nxt is not None else None)
        if arm>=3:
            item.update({k:sum(p[k] for p in stages[lo:hi]) for k in STAGES})
            require(item["work"]==item["outside"]+item["channels"] and
                    item["outside"]==item["pre"]+item["between"]+item["post"],"partition")
        rows.append(item)
    require(max(last_meta,last)<=info["joined"]<=info["closed"]<=info["verified"],"drain")
    summary=dict(**key,work=sum(r["work"] for r in rows),writes=len(region),late=sum(r["late"] for r in rows),
                 handoffs=sum(r["handoff"] for r in rows[:-1]),peak=max(r["unfinished"] for r in rows),
                 join=info["joined"]-tick,close=info["closed"]-info["joined"],closed_tail=info["closed"]-tick,
                 verify=info["verified"]-info["closed"],gc=info["gc_count"],gc_ms=info["gc_ms"],heap=info["heap"])
    return rows,summary


def load(root,suite,clock):
    meta=provenance(root)
    rows,windows,spikes=[],[],[]
    originals=run.fixture.trace()[0]
    for f,r in enumerate(meta["runs"]):
        folder=root/str(f)
        tables=[dict(groups(ref.duet.read(folder,name),(key,))) for name,key in
                (("files","phase"),("region","window"),("batches","window"))]
        last=0
        for w,(arm,info) in enumerate(zip(r["order"],ref.duet.read(folder,"windows"),strict=True),-6):
            arm=int(arm)
            parts=[d.pop((w,),[]) for d in tables]
            require(last<=info["setup"],"overlapping windows")
            last=info["verified"]
            items,summary=window(f,w,arm,info,*parts,clock,meta["input"]["packed"])
            if w<0:
                continue
            windows.append(dict(suite=suite,**summary))
            rows.extend(dict(suite=suite,**t) for t in items)
            for i,job in enumerate(parts[1]):
                a,b=job["start"],job["end"]
                if b-a<10*MS:
                    continue
                s=split(job,arm>=3)
                t=i//N
                x=originals[i]
                overlap=sum(max(0,min(b,y["end"])-max(a,y["begin"])) for y in parts[0])
                spikes.append(dict(suite=suite,fork=f,window=w,arm=arm,tick=t,index=i,x=x["x"],z=x["z"],
                                   work=b-a,queue=a-job["release"],overlap=overlap,
                                   dominant=max(STAGES[:5],key=s.get) if s else "unknown",
                                   **{k:s.get(k) for k in STAGES[:5]}))
        require(not any(tables),"orphan samples")
    return rows,windows,spikes


def pairs(rows):
    lookup={(r["suite"],r["fork"],r["block"],r["arm"],r["tick"]):r for r in rows}
    require(len(lookup)==len(rows)==2*FORKS*2*6*TICKS,"comparison size")
    for suite in ("runs","repeat"):
        for f in range(FORKS):
            for block in (0,1):
                for a,b in PAIRS:
                    for t in range(TICKS):
                        x,y=(lookup[suite,f,block,arm,t] for arm in (a,b))
                        yield dict(suite=suite,fork=f,block=block,tick=t,a=a,b=b,wa=x["window"],wb=y["window"],
                            **{k:y[k]-x[k] if k in y and k in x else None for k in METRICS+STAGES})


def effects(rows):
    for (a,b),items in groups(rows,("a","b")):
        earlier=[r for r in items if r["wa"]<r["wb"]]
        later=[r for r in items if r["wa"]>r["wb"]]
        require(len(earlier)==len(later)==FORKS*2*TICKS,"order bias")
        for k in METRICS+STAGES:
            if items[0][k] is None:
                continue
            def avg(g):
                return round(fmean(t[k] for t in g),3)
            proc=[avg(g) for _,g in groups(items,("suite","fork"))]
            omit=[(sum(proc)-x)/(len(proc)-1) for x in proc]
            yield dict(a=a,b=b,metric=k,**describe([r[k] for r in items]),higher=sum(r[k]>0 for r in items),
                       runs=avg([t for t in items if t["suite"]=="runs"]),
                       repeat=avg([t for t in items if t["suite"]=="repeat"]),
                       a_first=avg(earlier),b_first=avg(later),proc_low=min(proc),proc_high=max(proc),
                       proc_median=round(median(proc),3),proc_higher=sum(x>0 for x in proc),
                       omit_low=round(min(omit),3),omit_high=round(max(omit),3))


def summarize(rows):
    for (arm,),g in groups(rows,("arm",)):
        for k in (*METRICS,"prior","first","second","level_end",*STAGES):
            if k not in g[0]:
                continue
            v=[r[k] for r in g]
            timed=k not in ("worker_alloc","level_alloc","heap","prior","unfinished","miss","late")
            yield dict(arm=arm,metric=k,**describe(v),over50=sum(x>PERIOD for x in v) if timed else None)


def host_stages():
    """Repartition the historical RegionFile interval at the two channel boundaries."""
    exp=host.host.EXP
    host.provenance(exp)
    fixture=host.fixture()
    rows=[]
    for f,order in enumerate(host.ORDERS):
        folder=exp/"runs"/str(f)
        spans=host.read(folder/"probe.csv")
        for p,on in enumerate(order):
            if on!="1":
                continue
            ws=host.read(folder/f"writes{p}.csv")
            ss=[s for s in spans if s["phase"]==p]
            costs=[]
            for w,s,record in zip(ws,ss,fixture,strict=True):
                old=host.detail(w,s,record)
                d=split(dict(s,release=w["request"],start=w["file_start"],end=w["file_stop"]),True)
                require(d["outside"]==old["file_other"],"historical residual")
                costs.append(d)
            for t in range(TICKS):
                part=costs[t*N:(t+1)*N]
                require(len(part)==N,"historical coverage")
                totals={k:sum(x[k] for x in part) for k in STAGES}
                rows.append(dict(fork=f,phase=p,tick=t,work=totals["outside"]+totals["channels"],**totals))
    return rows


def report(root,out):
    clock=run.ref.clock()
    tables=[load(root/name,name,clock) for name in ("runs","repeat")]
    rows,windows,spikes=([r for table in group for r in table] for group in zip(*tables))
    comparisons=list(pairs(rows))
    stats=list(summarize(rows))
    effects_table=list(effects(comparisons))
    out.mkdir(parents=True,exist_ok=True)
    for name,table in (("host",host_stages()),("batches",rows),("windows",windows),("pairs",comparisons),("summary",stats),
                       ("effects",effects_table)):
        fields=dict.fromkeys(k for t in table for k in t)
        save(out,name,[{k:t.get(k) for k in fields} for t in table])
    with (out/"slow.csv").open("w",encoding="utf8",newline="") as stream:
        fields=("suite","fork","window","arm","tick","index","x","z","work","queue","overlap","dominant",*STAGES[:5])
        writer=csv.DictWriter(stream,fieldnames=fields,lineterminator="\n")
        writer.writeheader()
        writer.writerows(spikes)
    page=Path(__file__).with_name("region_view.html").read_text(encoding="utf8")
    fields=("suite","fork","block","window","arm","tick","work","worst","response","unfinished","metadata",
            "queue","worker_alloc",*STAGES)
    data=[{k:t[k] for k in fields if k in t} for t in rows]
    (out/"region.html").write_text(page.replace("@DATA@",json.dumps(data,separators=(",",":"))),
                                  encoding="utf8",newline="\n")
    print(f"Verified {len(windows)} timed windows, {len(rows)*N} ordered commits, {len(spikes)} calls >=10 ms")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.root,args.output)
