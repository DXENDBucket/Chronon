"""Experiment 35. Audit matched storage stages, observer cost and deadline sensitivity."""
import argparse
import json
from math import ceil
from pathlib import Path
from statistics import fmean
import struct
import tempfile
import zlib

import factor_report as base
import release_report as prior
import stages_runs as host
import stages_replay as replay
from factor_report import read
from release_report import MS,PERIOD,groups,save,require,earliest

ORDERS=("1001","0110","0011","1100","0101","1010")
FORKS=range(len(ORDERS))
N=40
BATCHES=12
COUNT=N*BATCHES
DEFLATE=("in_tag","in_tail","finish")
STAGES=("lookup","opening","tag_other","close_other","data","header","file_other","after")
PROBE=(*DEFLATE,"deflate","deflate_cpu","finish_cpu","calls","tail_calls","bytes")
COMMON=("before","region","work","response","worker_cpu","worker_alloc")
COSTS=(*COMMON,"after","wall","cpu","alloc","serialize","metadata","first_request_offset","prior",
       "unfinished","callback","gap","late","floor","offer","storage_wait","pending_end")


def verify_files(root,meta,names):
    require(meta["files"]=={f"{i}/{n}":host.lab.digest(root/str(i)/n)
                            for i in FORKS for n in names},"raw files")


def provenance(root):
    meta=json.loads((root/"runs/manifest.json").read_text())
    ref=replay.ref
    old=json.loads((ref.HOST/"manifest.json").read_text())
    prior.file_report.provenance(ref.HOST)
    require(tuple(meta["orders"])==host.ORDERS==ORDERS and
            tuple(meta["forks"])==host.FORKS==tuple(2*i for i in FORKS),"observer schedule")
    require(meta["sources"]==host.sources() and meta["flags"]==host.lab.FLAGS==ref.FLAGS and
            meta["seed"]==old["seed"] and meta["checked"]==[f"1022,{f}" for f in host.FORKS],"host or reload")
    control=meta["control"]
    require(control==old["classes"][0],"control")
    changes={"Save15","Save15$Write","mixin/Use22"}
    additions={"Probe35","Probe35$Span","Probe35$Deflate","mixin/Deflate35","mixin/Writes35"}
    def classes(names):
        return {"research/deadlines/"+n+".class" for n in names}
    require(meta["classes"].keys()==control.keys()|classes(additions)
            and {k for k,v in control.items() if meta["classes"][k]!=v}==classes(changes),"host classes")
    verify_files(root/"runs",meta,["contracts.txt","preflight.csv","prep.csv","other.csv","probe.csv",
                  *(f"{k}{p}.csv" for p in range(4) for k in ("ticks","writes"))])
    m=json.loads((root/"replay/manifest.json").read_text())
    original=json.loads((ref.EXP/"runs/manifest.json").read_text())
    require(m["sources"]==replay.sources() and all(original[k]==m[k] for k in
            ("flags","guards","libraries","java","javac","input","region","times")),"replay source or runtime")
    require(m["classes"].keys()==original["classes"].keys()|{"Release34$Span.class","Release34$Deflate.class"}
            and all(m["classes"][k]==v for k,v in original["classes"].items() if not k.startswith("Release34")),
            "replay classes")
    require(len(m["runs"])==len(ORDERS) and all((r["fork"],r["plan"],r["order"])==(i,replay.plan(i),ORDERS[i])
            and r["check"].startswith("RELEASE_OK 12 ") for i,r in enumerate(m["runs"])),"replay schedule")
    verify_files(root/"replay",m,[n+".csv" for n in ("files","region","batches","windows","probe")])


def fixture():
    with tempfile.TemporaryDirectory() as tmp:
        replay.fixture.prepare(tmp=Path(tmp))
        with (Path(tmp)/"plan").open("rb") as stream:
            rows=[]
            for i in range(COUNT):
                slot,pos,n=struct.unpack(">III",stream.read(12))
                rows.append((pos,len(zlib.decompress(stream.read(n)[5:]))))
            require(not stream.read(),"extra fixture data")
            return rows


def compression(s,length,limit):
    require(s["bytes"]==length and s["calls"]>0 and s["tail_calls"] in (0,1) and
            (s["tail_calls"] or not s["in_tail"]),"stream bytes or calls")
    wall=sum(s[k] for k in DEFLATE)
    require(min(s.values())>=0 and wall<=limit,"DEFLATE outside enclosing interval")
    return dict(**{k:s[k] for k in PROBE if k!="deflate"},deflate=wall)


def detail(w,s,ref):
    require(all(w[k]==s[k] for k in ("phase","row","x","z")) and s["thread"]>0,"detail ID")
    order=[w["enter"],s["stream"],s["opened"],s["tag"],s["written"],s["file"],w["file_start"],
           s["data_begin"],s["data_end"],s["head_begin"],s["head_end"],w["file_stop"],s["returned"],w["leave"]]
    require(order==sorted(order),"nested wall times")
    for unit in ("cpu","alloc"):
        seq=[s[k+"_"+unit] for k in ("stream","opened","tag","written","file","returned")]
        require(seq==sorted(seq) and seq[-1]-seq[0]<=w["write_"+unit],"thread counters")
    require(s["deflate_cpu"]+s["finish_cpu"]<=s["file_cpu"]-s["tag_cpu"] and
            s["data_cpu"]+s["head_cpu"]<=s["returned_cpu"]-s["file_cpu"],"nested CPU")
    pos=s["data_pos"]
    require(pos>=8192 and pos%4096==0 and (w["phase"]!=0 or pos==ref[0]) and
            (s["data_bytes"],s["head_pos"],s["head_bytes"])==(w["zlib"]+5,0,8192),"region frame")
    data=s["data_end"]-s["data_begin"]
    head=s["head_end"]-s["head_begin"]
    tag=s["written"]-s["tag"]
    close=w["file_start"]-s["written"]
    parts=compression(s,ref[1],tag+close)
    parts.update(lookup=s["stream"]-w["enter"],opening=s["tag"]-s["stream"],
        tag_other=tag-s["in_tag"],close_other=close-s["in_tail"]-s["finish"],
        data=data,header=head,file_other=w["file_stop"]-w["file_start"]-data-head,
        after=w["leave"]-w["file_stop"],data_cpu=s["data_cpu"],head_cpu=s["head_cpu"],
        data_bytes=s["data_bytes"],head_bytes=s["head_bytes"])
    require(min(parts.values())>=0 and sum(parts[k] for k in STAGES)+parts["deflate"]==w["leave"]-w["enter"],
            "storage partition")
    return parts


def totals(parts):
    return {k:sum(a[k] for a in parts) for k in parts[0]}


def batches(ws,ts,bs,probe,ref):
    require(len(ws)==COUNT and len(probe) in (0,COUNT),"write count")
    parts=[detail(w,s,x) for w,s,x in zip(ws,probe,ref,strict=True)] if probe else []
    costs=[w["leave"]-w["enter"] for w in ws]
    releases=[w["request"] for w in ws]
    models={"floor":costs,"no_region":[c-w["file_stop"]+w["file_start"] for w,c in zip(ws,costs)]}
    if parts:
        for pct in range(0,101,5):
            models[f"cut{pct}"]=[c-d["deflate"]*pct//100 for c,d in zip(costs,parts)]
    schedules={k:[v for v,_ in earliest(releases,a)] for k,a in models.items()}
    for i,b in enumerate(bs):
        a,z=i*N,(i+1)*N
        first=ts[i]["begin"]
        last=ws[z-1]
        part=ws[a:z]
        end=last["leave"]
        start=max(ws[a]["request"],ws[a-1]["leave"] if a else 0)
        floors={k:v[z-1]-first for k,v in schedules.items()}
        require(max(floors.values())==floors["floor"]<=end-first and b["last_done"]==last["done"]
                and end-start>=b["worker"],"completion bound")
        row=dict(fork=b["fork"],phase=b["phase"],row=i,on=int(bool(parts)),wall=b["wall"],
                 cpu=ts[i]["cpu"],alloc=ts[i]["alloc"],serialize=b["serialize"],metadata=b["metadata"],
                 gc_ms=ts[i]["gc_ms"],before=b["before"],region=b["region"],after=b["after"],work=b["worker"],
                 worker_cpu=sum(w["write_cpu"] for w in part),worker_alloc=sum(w["write_alloc"] for w in part),
                 response=end-first,callback=last["done"]-first,late=int(end-first>PERIOD),
                 first_request_offset=ws[a]["request"]-first,last_request_offset=last["request"]-first,
                 prior=b["prior"],pending_end=b["pending_end"],offer=b["offer"],storage_wait=b["max_wait"],
                 gap=end-start-b["worker"],unfinished=sum(w["done"]>first+PERIOD for w in ws[:z]),
                 **{k:floors[k] for k in ("floor","no_region")})
        if parts:
            row.update(totals(parts[a:z]))
        yield row,floors


def read_host(root,ref):
    trials,windows,ticks,model=[],[],[],[]
    reference=[read(replay.ref.TRACE/f"writes{p}.csv") for p in range(4)]
    for i in FORKS:
        folder=root/str(i)
        detail_rows=read(folder/"probe.csv")
        require([r["phase"] for r in detail_rows]==
                [p for p,on in enumerate(ORDERS[i]) if on=="1" for _ in range(COUNT)],"probe coverage")
        for p,(ts,bs,w,bg,skipped) in enumerate(base.common.measure(root,i,lambda f,p:(0,0,0))):
            ws=read(folder/f"writes{p}.csv")
            base.check_mailbox(ws,skipped)
            require(len(ws)==len(reference[p])==COUNT and all(x[k]==y[k] for x,y in zip(ws,reference[p])
                    for k in ("row","x","z","full","palettes","zlib")),"changed target input")
            probe=[r for r in detail_rows if r["phase"]==p]
            for row,floors in batches(ws,ts,bs,probe,ref):
                trials.append(row)
                if probe:
                    model.append(dict(fork=i,phase=p,row=row["row"],response=row["response"],**floors))
            for t in ts:
                ticks.append(dict(on=int(bool(probe)),**{k:t[k] for k in
                     ("fork","phase","tick","row","wall","cpu","alloc","heap","gc_ms","waited_ms","blocked_ms",
                      "pending","oldest","other","completed_since_previous","serialize","metadata")}))
            windows.append(dict(on=int(bool(probe)),**{k:w[k] for k in
                     ("fork","phase","writes","other","gap","crossings","last_prior","growing","peak",
                      "tail","end_pending","latency","latency95","gc_ms","over50","mean","p50","p95","p99",
                      "cpu","alloc","heap_max","mailbox_cpu","mailbox_alloc")}))
    return trials,windows,ticks,model


def read_replay(root,ref):
    clock=replay.ref.clock()
    trials,windows=[],[]
    for i in FORKS:
        folder=root/str(i)
        probe=read(folder/"probe.csv")
        require([(s["window"],s["index"]) for s in probe]==
                [(p,j) for p,on in enumerate(ORDERS[i]) if on=="1" for j in range(COUNT)],"replay probe ID")
        tables=[dict(groups(prior.duet.read(folder,name),(key,))) for name,key in
                (("files","phase"),("region","window"),("batches","window"))]
        last=0
        for p,(arm,info) in enumerate(zip(replay.plan(i),read(folder/"windows.csv"),strict=True),-8):
            sets=[d.pop((p,),[]) for d in tables]
            require(info["setup"]>=last,"overlapping windows")
            last=info["verified"]
            items,stats=prior.window(i,p,int(arm),info,*sets,clock)
            if p<0:
                continue
            require(arm=="6","wrong replay")
            spans=[s for s in probe if s["window"]==p]
            region=sets[1]
            parts=[compression(s,x[1],b["packed"]-b["begin"])
                   for s,x,b in zip(spans,ref,region,strict=True)] if spans else []
            windows.append(dict(on=int(bool(parts)),**stats))
            for j,t in enumerate(items):
                a,z=N*j,N*(j+1)
                data=sum(b["data"]-b["packed"] for b in region[a:z])
                row=dict(fork=i,phase=p,row=j,on=int(bool(parts)),work=t["work"],before=t["pack"],region=t["io"],
                         worker_cpu=t["worker_cpu"],worker_alloc=t["worker_alloc"],response=t["region_response"],
                         data=data,header=t["io"]-data,late=t["late"],prior=t["prior"],unfinished=t["unfinished"])
                if parts:
                    row.update(totals(parts[a:z]))
                trials.append(row)
        require(not any(tables),"orphan replay data")
    return trials,windows


def slow_peers(root):
    """Keep all matching measured hosts for every channel call taking at least 10 ms."""
    rows=[]
    marked=set()
    for f,order in enumerate(ORDERS):
        folder=root/str(f)
        probe=read(folder/"probe.csv")
        for p,on in enumerate(order):
            if on=="0":
                continue
            ticks=read(folder/f"ticks{p}.csv")
            jobs=read(folder/f"writes{p}.csv")
            spans=[x for x in probe if x["phase"]==p]
            for i,(s,w) in enumerate(zip(spans,jobs,strict=True)):
                for k in ("data","head"):
                    a,b=s[k+"_begin"],s[k+"_end"]
                    if b-a>=10*MS:
                        marked.add((p,i,k))
                    overlap=sum(max(0,min(t["level_stop"],b)-max(t["level_start"],a)) for t in ticks)
                    rows.append(dict(phase=p,index=i,call=k,fork=f,row=w["row"],x=w["x"],z=w["z"],
                                     pos=s[k+"_pos"],size=s[k+"_bytes"],full=w["full"],
                                     start=a-ticks[w["row"]]["begin"],end=b-ticks[w["row"]]["begin"],
                                     duration=b-a,level_overlap=overlap,slow=int(b-a>=10*MS)))
    peers=[x for x in rows if (x["phase"],x["index"],x["call"]) in marked]
    require(len(peers)==3*len(marked),"missing channel peer")
    for key,g in groups(peers,("phase","index","call")):
        require(len({(x["full"],x["size"]) for x in g})==1 and any(x["slow"] for x in g),"changed peer")
    return sorted(peers,key=lambda x:(x["phase"],x["index"],x["call"],x["fork"]))


def describe(values):
    v=sorted(values)
    n=len(v)
    return dict(n=n,mean=round(fmean(v),3),low=v[0],p50=v[ceil(n*.50)-1],p95=v[ceil(n*.95)-1],
                p99=v[ceil(n*.99)-1],high=v[-1])


def summarize(label,on,rows,fields):
    for k in fields:
        v=[r[k] for r in rows]
        yield dict(sample=label,on=on,metric=k,**describe(v),
                   over50=sum(x>PERIOD for x in v) if k not in
                   ("worker_alloc","alloc","heap","bytes","data_bytes","head_bytes","prior","pending_end",
                    "unfinished","late","gc_ms","calls","tail_calls") else None)


def changes(label,trials):
    lookup={(t["fork"],t["phase"],t["row"]):t for t in trials}
    require(len(lookup)==len(trials) and set(lookup)=={(i,p,j) for i in FORKS for p in range(4)
            for j in range(BATCHES)} and
            all(t["on"]==int(ORDERS[i][p]) for (i,p,j),t in lookup.items()),"trial schedule")
    fields=COSTS if label=="host" else COMMON
    def effect(kind,index,p,items):
        a,b=[[t for t in items if t["on"]==v] for v in (0,1)]
        require(len(a)==len(b)>0,"unbalanced comparison")
        return dict(sample=label,pair=kind,fork=index,phase=p,
                    **{k:round(fmean(t[k] for t in b)-fmean(t[k] for t in a),3) for k in fields})
    for i in FORKS:
        yield effect("process",i,-1,[t for t in trials if t["fork"]==i])
        if i%2==0:
            for p in range(4):
                yield effect("input",i,p,[lookup[f,p,j] for f in (i,i+1) for j in range(BATCHES)])


def comparisons(host_rows,replayed,prior_rows):
    # Keep the historical host exception visible with the same stage definitions.
    old=read(replay.ref.TRACE/"writes0.csv")
    groups0=[old[j:j+N] for j in range(0,COUNT,N)]
    intervals=[dict(before=sum(x["file_start"]-x["enter"] for x in g),
                    region=sum(x["file_stop"]-x["file_start"] for x in g),
                    after=sum(x["leave"]-x["file_stop"] for x in g),
                    work=sum(x["leave"]-x["enter"] for x in g)) for g in groups0]
    def group(name,on,p,ts):
        return dict(sample=name,on=on,phase=p,n=len(ts),**{k:round(fmean(r[k] for r in ts),3)
                    for k in ("before","region","after","work","deflate","rest","data","header")
                    if k in ts[0]},**{"work_"+k:v for k,v in describe([r["work"] for r in ts]).items()
                                    if k not in ("n","mean")})
    yield group("26.3",-1,0,intervals)
    yield group("34.6",-1,0,[dict(before=r["pack"],region=r["io"],work=r["work"]) for r in prior_rows if r["arm"]==6])
    for label,items in (("host",host_rows),("replay",replayed)):
        for on in (0,1):
            for p in (-1,0,1,2,3):
                yield group(label,on,p,[r for r in items if r["on"]==on and p in (-1,r["phase"])])


def report(root,out):
    provenance(root)
    previous,_=prior.load(replay.ref.EXP/"runs")
    ref=fixture()
    h,windows,ticks,model=read_host(root/"runs",ref)
    r,rewindows=read_replay(root/"replay",ref)
    stats,pairs=[],[]
    for label,items in (("host",h),("replay",r)):
        for t in items:
            if t["on"]:
                t["rest"]=t["before"]-t["deflate"]
        pairs.extend(changes(label,items))
        for on in (0,1):
            part=[t for t in items if t["on"]==on]
            fields=[k for k in part[0] if k not in ("fork","phase","row","on")]
            stats.extend(summarize(label,on,part,fields))
            if label=="host":
                for save_tick,name in ((True,"save"),(False,"drain")):
                    group=[t for t in ticks if t["on"]==on and (t["row"]>=0)==save_tick]
                    stats.extend(summarize(name,on,group,("wall","cpu","alloc","heap","gc_ms")))
    compare=list(comparisons(h,r,previous))
    peers=slow_peers(root/"runs")
    for row in model:
        require(row["floor"]==row["cut0"] and all(row[f"cut{p}"]>=row[f"cut{p+5}"] for p in range(0,100,5)),
                "cut order")
    stats.extend(summarize("bound",1,model,list(model[0])[3:]))
    out.mkdir(parents=True,exist_ok=True)
    if peers:
        save(out,"peers",peers)
    else:
        # A rerun without outliers must not carry forward a previous trial's rows.
        (out/"peers.csv").write_text("phase,index,call,fork,row,x,z,pos,size,full,start,end,duration,level_overlap,slow\n",
                                     encoding="utf8",newline="\n")
    for name,rows in (("batches",h),("replayed",r),("windows",windows),("replay_windows",rewindows),
                      ("ticks",ticks),("model",model),("summary",stats),("observer",pairs),("comparison",compare)):
        fields=dict.fromkeys(k for t in rows for k in t)
        save(out,name,[{k:t.get(k) for k in fields} for t in rows])
    page=Path(__file__).with_name("stages_view.html").read_text(encoding="utf8")
    for key,rows,keys in (("BATCHES",h,("fork","phase","on","row","work","wall","response","prior","unfinished",
                                       "before","region",*STAGES,*DEFLATE,"deflate","floor","no_region")),
                          ("MODEL",model,tuple(model[0]))):
        values=[{k:r[k] for k in keys if k in r} for r in rows]
        page=page.replace("@"+key+"@",json.dumps(values,separators=(",",":")))
    (out/"stages.html").write_text(page,encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report(args.root,args.output)
