"""Audit the fixed-coordinate intervention before comparing complete main loops."""
from collections import defaultdict
import gzip
import json
from statistics import mean,median
import re
import struct

import steady232_runs as d
import cover219_report as r
from cover219_report import check,cli,write

SETTINGS=["difficulty=peaceful","simulation-distance=6","spawn-animals=false",
          "spawn-monsters=false","view-distance=6"]
CLASSES="aqb aqo aqs aqv aqw bsr".split()


def profile(j,lines):
    mode=d.mode(j)
    expected=["CABLE232 near "+mode]
    if mode=="live":
        expected+=["NEAR class "+cls+" live" for cls in CLASSES]+["NEAR measured live"]
    check(len(lines)==len(SETTINGS)+1+len(expected) and lines[:5]==SETTINGS and
          lines[6:]==expected,"loaded probes")
    count=re.fullmatch(r"CABLE232 misses ([0-9]+)",lines[5])
    check(count is not None,"miss counter")
    return int(count[1])


def one(path,j):
    misses=profile(j,(path/(j+"-profile.txt")).read_text(encoding="ascii").splitlines())
    result=r.one(path,j,quiet=True)
    rows,loop,stock,requests,data=result
    probes=sum(v["probes"] for v in rows)
    check(not data and probes==18816*96 and 0<=misses<=probes,"measured coordinate reads")
    check(all(t["chunks_ns"]<=v["host"] for v,t in zip(rows,loop,strict=True)),"host scope")
    return result,misses


def summarize(tables,j,result,misses):
    r.summarize(tables,j,result)
    rows,loop,stock,requests,_=result
    lookups=[item["ns"]/1000 for item in requests[1:-1]]
    tables["checks"].append(dict(job=j,mode=d.mode(j),players=len(r.people(j[-1])),
        topology_calls=sum(v["probes"] for v in rows),new_coordinates=misses,
        port_calls=sum(v["checks"] for v in rows),physical=stock["physical"],
        client_queries=len(lookups),handler_mean_us=mean(lookups) if lookups else "",
        handler_p50_us=median(lookups) if lookups else "",handler_max_us=max(lookups,default="")))
    for phase,l,h in r.SCENES:
        for part in ("all","due","quiet"):
            group=[(rows[i],loop[i]) for i in range(l,h) if part=="all" or (part=="due")==(i%8==0)]
            chunks=[t["chunks_ns"] for v,t in group]
            tables["components"].append(dict(job=j,scene=phase,part=part,n=len(group),
                chunks_us=mean(chunks)/1000,chunks_p50_us=median(chunks)/1000,
                alloc_p50_B=median(t["alloc"] for v,t in group),
                unload_us=mean(t["unload_ns"] for v,t in group)/1000,
                topology_us=mean(v["topology"] for v,t in group)/1000,
                other_host_us=mean(v["host"]-t["chunks_ns"] for v,t in group)/1000,
                outside_us=mean(t["span"]-t["idle"]-t["yield_ns"]-v["wall"] for v,t in group)/1000))


def pairs(tables):
    def key(v): return v["job"],v["scene"],v["part"]
    times={key(v):dict(v) for v in tables["timing"] if v["scope"]=="loop"}
    for v in tables["components"]:
        t=times[key(v)]
        check(t["n"]==v["n"] and abs(t["mean_us"]-t["engine_us"]-v["chunks_us"]-
              v["other_host_us"]-v["outside_us"])<1e-6,"component sum")
        t.update(v)
    for first,second in zip(d.JOBS[::2],d.JOBS[1::2],strict=True):
        a,b=sorted((first,second))
        check(a[1]+b[1]=="AB" and a[::2]==b[::2],"paired schedule")
        for phase,_,_ in r.SCENES:
            for part in ("all","due","quiet"):
                live,off=times[a,phase,part],times[b,phase,part]
                check(all(live[k]==off[k] for k in ("n","sent","stateCalls","checks","payload","probes")),
                      "work mismatch")
                tables["pairs"].append(dict(pair=a[::2],order=first[1]+second[1],scene=phase,part=part,n=off["n"],
                    off_us=off["mean_us"],live_us=live["mean_us"],pct=100*(live["mean_us"]/off["mean_us"]-1),
                    off_chunks_us=off["chunks_us"],live_chunks_us=live["chunks_us"],
                    **{k:live[k]-off[k] for k in (
                        "mean_us","p50_us","p95_us","p99_us","max_us","over50","cpu_us","cycles","alloc_B",
                        "host_us","engine_us","chunks_us","chunks_p50_us","alloc_p50_B","other_host_us","outside_us",
                        "unload_us","topology_us")}))


def counterexample():
    """Replay only slot ownership and exact predicate values, never chunk readiness."""
    root=d.lab.ROOT/"experiments/226/runs"
    name="1T-points226.bin.gz"
    digest=json.loads((root/"manifest.json").read_text(encoding="utf8"))["files"][name]
    check(d.lab.digest(root/name)==digest,"226 digest")
    data=gzip.decompress((root/name).read_bytes())
    windows=defaultdict(list)
    square={(x+i,z) for x in (0,32) for i in range(-6,7) for z in range(-6,7)}
    for step,x,z,mask,*_ in struct.iter_unpack(">Hhh6BI",data):
        if 398<=step<=512 and mask&2:
            windows[step].append((x,z,bool(mask&4)))
    check(list(windows)==list(range(398,513)) and all(
        len(rows)==338 and {(x,z) for x,z,_ in rows}==square for rows in windows.values()),"fixed regions")
    for dx,dz in ((32,0),(67,-1)):
        players=((12.5,3.5),(dx*16+10.5,dz*16+3.5))
        trace=[]
        for rows in windows.values():
            wave=[]
            for x,z,answer in rows:
                if x>=16: x,z=x-32+dx,z+dz
                check(answer==any((x*16+8-a)**2+(z*16+8-b)**2<16384 for a,b in players),"translation")
                wave.append(((x,z),answer))
            trace.append(wave)
        for ways in (1,2):
            for invalidate in (False,True):
                slots=defaultdict(list)
                hits=[]
                replacements=0
                for wave in trace:
                    if invalidate: slots.clear()
                    n=0
                    for (x,z),answer in wave:
                        cell=slots[(x+67*z)%(2048//ways)]
                        for i,(a,b,result) in enumerate(cell):
                            if (x,z)==(a,b):
                                check(result==answer,"cached value")
                                cell.pop(i)
                                n+=1
                                break
                        if len(cell)==ways:
                            cell.pop(0)
                            replacements+=1
                        cell.append((x,z,answer))
                    hits.append(n)
                yield dict(dx=dx,dz=dz,ways=ways,reset_each=int(invalidate),ticks=len(trace),
                    slots_used=len(slots),keys=338,accesses=len(trace)*338,hits=sum(hits),
                    evictions=replacements,first=hits[0],min_after=min(hits[1:]),max_after=max(hits[1:]),
                    warm_pct=100*mean(hits[1:])/338)


def report(root,out):
    path=root/"runs"
    files=[s for s in r.names(d.JOBS) if not s.endswith("-cover.csv.gz")]
    files.extend(j+"-profile.txt" for j in d.JOBS)
    r.metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(r.prev.old.seed(path))
    tables["collisions"].extend(counterexample())
    for j in d.JOBS:
        summarize(tables,j,*one(path,j))
    pairs(tables)
    write(tables,out)


if __name__=="__main__":
    cli(report)
