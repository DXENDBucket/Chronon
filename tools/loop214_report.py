"""Account for the entire period. Only direct voluntary pacing waits are subtracted."""
from qa_pointer import sources_match
from collections import defaultdict
import csv
import gzip
import json
from statistics import mean
import loop214_runs as d
import line205_report as events
import traffic213_report as old
from traffic213_report import b,check,read,f,write,cli

SECTION="pace managed task chunk park send save player blocks chunks unload connection".split()


def people(j):
    if j[-1] in "ONM":
        return ["ChrononTest"]+(["ChrononTwo"] if j[-1]=="M" else [])
    return ["Menu"] if j[-1]=="C" else []


def validate(rows,loop,j,players,requests,kind="GQ"):
    trace=not j.endswith("A")
    check(len(loop)==len(rows)==768 and loop[0]["start"]==0,"length")
    b.audit(rows,kind,players)
    check((rows[-1]["begin"]>36_000_000_000)==(not j.endswith("S")),"cadence")
    covered=0
    for i,(r,t) in enumerate(zip(rows,loop,strict=True)):
        check(t["step"]==i+1 and t["start"]==covered and t["trace"]==int(trace),"gap")
        covered+=t["span"]
        check(all(x>=0 for x in t.values()) and t["engine"]==r["engine"] and t["cycles"]>0 and
              t["span"]>=t["body"]+t["engine"]>=r["wall"],"clock")
        check(t["idle"]<=t["park_ns"]<=t["span"] and t["idle_n"]<=t["park_n"] and
              t["idle_n"]==t["yield_n"] and t["idle"]+t["yield_ns"]<=t["pace_ns"]<=t["span"]-t["body"]-t["engine"],"idle")
        check(t["task_matched"]<=t["task_n"] and t["task_wait_max"]<=t["task_delay"] and
              t["chunk_hits"]<=t["chunk_n"],"work")
        check(all(t[k+"_ns"]<=t["span"] for k in SECTION),"bounds")
        check((t["connection_n"],t["player_n"],t["pace_n"])==(1,players,1) if trace else
              not any(t[k+"_n"] or t[k+"_ns"] for k in SECTION),"coverage")
    check(all((sum(t[k] for t in loop)>0)==bool(players) for k in ("pkt_in","pkt_out","byte_in","byte_out")),"codec")
    for item in requests[1:-1]:
        if item["inside"]: continue
        t=loop[item["step"]-1]
        check(t["span"]-t["idle"]-t["yield_ns"]-t["body"]-t["engine"]>=item["ns"],"request not accounted")


def one(path,j):
    a=j[-1]
    raw=(path/(j+".txt")).read_text()
    check(raw.splitlines()[:8]==b.v.HEADER and raw.splitlines()[-1]=="All dimensions are saved" and
          ("Sprint completed" in raw)==(a=="S") and
          "cells=128 put=20480,20480 pick=0,0" in raw and
          "cells=0 put=20480,20480 pick=20480,20480" in raw,"lifecycle")
    hooks=set(map(int,(path/(j+"-hooks.txt")).read_text().split()))
    ps=people(j)
    players=0 if a=="C" else len(ps)
    check((not hooks) if a=="A" else set(range(13+2*int(bool(players))))<=hooks,"hooks")
    rows=read(path/(j+".csv.gz"))
    loop=read(path/(j+"-loop.csv.gz"))
    log=(path/(j+"-timing.txt")).read_text()
    clients={who:(path/(j+"-"+who+".txt")).read_text() for who in ps}
    for who,text in clients.items():
        check("Setting user: "+who in text and ("Connecting to 127.0.0.1" in text)==bool(players),"client")
        if players:
            pos="10.500000" if who=="ChrononTwo" else "12.500000"
            check(log.index(who+" joined the game")<log.index("Teleported "+who+" to "+pos)<
                  log.index("LIVE measured 768")<log.index(who+" left the game"),"position")
    requests=[]
    if a=="O":
        requests=old.inspect(j,log,clients["ChrononTest"],rows)
    else:
        check("REQUEST" not in log and log.index("READY 520")<log.index("LIVE measured 768"),"no request")
    validate(rows,loop,j,players,requests)
    return rows,loop,b.disk(path,j,"GQ"),requests


def frames(path,loop):
    spans={}
    detail=defaultdict(lambda:defaultdict(list))
    with gzip.open(path,"rt",encoding="ascii",newline="") as stream:
        for seq,kind,start,end in list(csv.reader(stream))[1:]:
            i,a,b=map(int,(seq,start,end))
            if kind=="frame":
                check(i==len(spans)+1 and a==0 and b>0,"jfr sequence")
                spans[i]=b
            else:
                check(kind in (*events.KINDS,"Compilation") and 0<=a<b<=spans[i],"jfr bounds")
                detail[i][kind].append((a,b))
    check(len(spans)>=520+768,"jfr warmup")
    for i,t in enumerate(loop,len(spans)-767):
        e=detail[i]
        yield dict(step=t["step"],seq=i,span=t["span"],jfr=spans[i],idle=t["idle"],work=t["span"]-t["idle"]-t["yield_ns"],
            gc=events.duration(e["GCPhasePause"]),safepoint=events.duration(e["SafepointBegin"]),
            compiling=events.duration(e["Compilation"]),loads=events.duration(e["ClassLoad"]),
            park=events.duration(e["ThreadPark"]),
            sync=events.duration(interval for k in events.SYNC if k!="ThreadPark" for interval in e[k]))


def costs(rows,loop):
    for r,t in zip(rows,loop,strict=True):
        total=t["span"]-t["idle"]-t["yield_ns"]
        yield dict(r,wall=total,host=total-r["engine"],cpu=t["cpu"],cycles=t["cycles"],alloc=t["alloc"])


def tables_for(tables,j,rows,loop):
    on=not j.endswith("A")
    corrected=list(costs(rows,loop))
    if on:
        for k in range(6):
            tables["capacity"].append(f.capacity(j,str(k),corrected[128*k:128*(k+1)]))
    for name,l,h in (("warm",0,128),("steady",128,640),("drain",640,768),("all",0,768)):
        sample=loop[l:h]
        for kind,data in (("tick",rows),("loop",corrected)):
            if kind=="loop" and not on: continue
            scan=data[l:h]
            for part,partrows in (("all",scan),("due",scan[::8]),("quiet",[r for i,r in enumerate(scan) if i%8])):
                line=f.timing(j,name,part,partrows)
                tables["timing"].append(dict(line,scope=kind,cycles=mean(r["cycles"] for r in partrows),
                    **{k:sum(r[k] for r in partrows) for k in ("sent","stateCalls","payload","probes")}))
        interval=dict(job=j,scene=name,n=h-l,span_us=mean(t["span"] for t in sample)/1000,
                      body_us=mean(r["wall"] for r in rows[l:h])/1000)
        if not on: continue
        interval.update(yield_us=mean(t["yield_ns"] for t in sample)/1000,
            idle_us=mean(t["idle"] for t in sample)/1000,
            extra_us=mean(t["span"]-t["idle"]-t["yield_ns"]-r["wall"] for t,r in zip(sample,rows[l:h]))/1000,
            blocked_park_us=mean(t["park_ns"]-t["idle"] for t in sample)/1000,
            **{k:sum(t[k] for t in sample) for k in ("queued","idle_n","task_matched","chunk_hits","byte_in",
                                                   "pkt_in","byte_out","pkt_out","task_delay")},
            max_task_wait_ns=max(t["task_wait_max"] for t in sample))
        tables["period"].append(interval)
        for label,values in (("outer",[t["span"]-t["idle"]-t["yield_ns"]-r["wall"]
                                       for t,r in zip(sample,rows[l:h],strict=True)]),
                             ("task",[t["task_ns"] for t in sample]),
                             ("chunk_poll",[t["chunk_ns"] for t in sample]),
                             ("loop",[t["span"]-t["idle"]-t["yield_ns"] for t in sample])):
            rank=max(range(len(values)),key=values.__getitem__)
            t=sample[rank]
            tables["slow"].append(dict(job=j,scene=name,metric=label,step=t["step"],max_ns=values[rank],
                **{k:t[k] for k in ("span","idle","idle_n","yield_ns","task_n","task_ns","task_wait_max",
                    "chunk_n","chunk_hits","chunk_ns","player_ns","save_ns","queued","cycles","alloc")},
                tick=rows[l+rank]["wall"],outside=t["span"]-t["idle"]-t["yield_ns"]-rows[l+rank]["wall"]))
        for k in SECTION:
            tables["sections"].append(dict(job=j,scene=name,name=k,calls=sum(r[k+"_n"] for r in sample),
                mean_us=mean(r[k+"_ns"] for r in sample)/1000,max_us=max(r[k+"_ns"] for r in sample)/1000))


def report(root,out):
    path=root/"runs"
    files=[j+s for j in ["seedGI",*d.JOBS] for s in (*f.SUFFIX,"-south.bin")]
    files.extend(j+k for j in d.JOBS for k in ("-timing.txt","-hooks.txt","-loop.csv.gz"))
    files.extend(j+"-"+who+".txt" for j in d.JOBS for who in people(j))
    meta=f.old.manifest(path,[*files,"0J-jfr.csv.gz"])
    demo=json.loads((b.d.q.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(meta["jobs"]==d.JOBS and sources_match(meta["sources"],d.sources()) and meta["snapshot"] and
          meta["flags"]==d.lab.FLAGS and all(meta["server"].get(k)==v for k,v in demo["server"].items()
                                           if k!="chronon.jar"),"inputs")
    tables=defaultdict(list)
    tables["stock"].append(old.seed(path))
    for j in d.JOBS:
        check(meta["clients"][j]=={who:demo["client"] for who in people(j)},"client match")
        rows,loop,stock,requests=one(path,j)
        tables["stock"].append(stock)
        tables["requests"].extend(requests)
        tables_for(tables,j,rows,loop)
        if j=="0J":
            tables["events"].extend(frames(path/"0J-jfr.csv.gz",loop))
    for kind,comparisons in (("tick",("AB","BN","NO")),("loop",("BN","NO"))):
        for i in range(3):
            group={r["job"][-1]:r for r in tables["timing"] if r["scope"]==kind and r["part"]=="all"
                   and r["scene"]=="steady" and r["job"][0]==str(i)}
            for a,z in comparisons:
                tables["pairs"].append(dict(scope=kind,group=i,before=a,after=z,
                    **{k:group[z][k]-group[a][k] for k in ("mean_us","p99_us","cpu_us","cycles","alloc_B",
                                                          "host_us","engine_us")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
