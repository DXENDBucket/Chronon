"""Audit the complete 206 factory, player count and main-thread sections separately."""
from qa_pointer import sources_match
import json
from collections import defaultdict
from statistics import mean,median
import visible207_runs as d
import grid206_report as r
from grid206_report import f,n,read,write,check,cli

SECTIONS=[x[0] for x in d.phase.SITES+d.EXTRA]+d.SPECIAL[:2]
NETWORK=("pkt_in","byte_in","pkt_out","byte_out")


def names(j):
    if j.endswith("B"): return []
    if j.endswith("C"): return ["Menu"]
    return ["ChrononTest"]+(["ChrononTwo"] if j.endswith("M") else [])


def one(path,j):
    people=names(j)
    count=0 if people==["Menu"] else len(people)
    text=(path/(j+".txt")).read_text()
    lines=text.splitlines()
    check([l for l in lines if l.startswith("LIVE module=") or l.startswith("LIVE tickHook=")]==n.HEADER and
          "SCOPE phase 640" in lines and "LIVE measured 768" in lines and lines[-1]=="All dimensions are saved"
          and "ports=1024 in=20480,20480,40960 out=20480,20480 active=0 records=0 players="+str(count) in text,
          "complete lifecycle")
    for who in people:
        log=(path/(j+"-"+who+".txt")).read_text()
        check(f"Setting user: {who}" in log and ("Connecting to 127.0.0.1" in log)==(who!="Menu"),"client")
        if who!="Menu":
            check(lines.index(who+" joined the game") < lines.index("LIVE measured 768") <
                  lines.index(who+" left the game"),"session")
        if who=="ChrononTest":
            check("[Chronon] #0 @ 1,1,1" in log,"interaction")
        if who!="Menu":
            x=10.5 if who=="ChrononTwo" else 512.5 if j.endswith("F") else 12.5
            tp=f"Teleported {who} to {x:.6f}, -60.000000, 3.500000"
            check(tp in lines and lines.index(tp)<lines.index("LIVE measured 768"),"position")
    if count:
        check(all("SCOPE hook "+k in lines for k in ("decoder","encoder","drive","session","chunkSend")),"hooks")
    if j.endswith("A"):
        check([l for l in lines if l.startswith("[Server] LEVER_")]==
              [f"[Server] LEVER_{i}_{str(bool(i%2)).lower()}" for i in range(31)],"lever sequence")
    rows=read(path/(j+".csv.gz"))
    for i,t in enumerate(rows):
        check(t["players"]==count and t["seq"]==rows[0]["seq"]+i and t["seq"]>=640,"clock or player count")
        check(t["scope"]==1 and t["root_n"]==1 and t["level_n"]==3 and t["chunks_n"]>=1 and
              0<t["root_ns"]<=t["host"] and t["session_n"]==count,"scope")
        check(all(0<=t[k+"_ns"]<=t["root_ns"] and 0<=t[k+"_B"]<=t["root_B"]
                  and t[k+"_n"]>=0 for k in SECTIONS),"main thread bounds")
        check(all(t[k]>=0 for k in NETWORK),"negative")
    # The 206 auditor only needs the connected/not-connected bit. Actual number checked above.
    r.audit([t|{"players":int(bool(t["players"]))} for t in rows],"1024-0O" if count else "1024-0P",1024)
    check(all((sum(t[k] for t in rows[1:])>0)==bool(count) for k in NETWORK),"packets")
    return rows,r.disk(path,j,1024)


def report(root,out):
    path=root/"runs"
    info=f.old.manifest(path,[j+s for j in d.JOBS for s in (*f.SUFFIX,"-south.bin")]+
                       [f"{j}-{who}.txt" for j in d.JOBS for who in names(j)])
    demo=json.loads((d.n.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(info["jobs"]==d.JOBS and sources_match(info["sources"],d.sources()) and info["snapshot"] and
          info["flags"]==d.lab.FLAGS and all(info["clients"][j]=={who:demo["client"] for who in names(j)}
                                         for j in d.JOBS),"environment")
    tables=defaultdict(list)
    for j in d.JOBS:
        rows,stock=one(path,j)
        tables["stock"].append(stock)
        for k in range(6):
            tables["capacity"].append(f.capacity(j,str(k),rows[k*128:(k+1)*128]))
        for name,l,h in (("warm",0,128),("steady",128,640),("tail",664,768),("all",0,768)):
            part=rows[l:h]
            tables["cadence"].append(f.gaps(j,name,part))
            for which,sample in (("all",part),("due",part[::8]),("quiet",[t for k,t in enumerate(part) if k%8])):
                line=f.timing(j,name,which,sample)
                line.update(cycles=mean(t["cycles"] for t in sample),
                            **{k:sum(t[k] for t in sample) for k in ("probes","stateCalls","payload","taken","sent")})
                tables["timing"].append(line)
            tables["network"].append(dict(job=j,scene=name,first_seq=part[0]["seq"],time=part[0]["time"],
                n=len(part)-int(l==0),players=part[0]["players"],**{k:sum(t[k] for t in part[int(l==0):]) for k in NETWORK}))
            for key in SECTIONS:
                times=[t[key+"_ns"]/1000 for t in part]
                tables["sections"].append(dict(job=j,scene=name,name=key,count_only=int(key in d.COUNTS),
                    calls=sum(t[key+"_n"] for t in part),n=len(part),mean_us=mean(times),median_us=median(times),
                    max_us=max(times),alloc_B=mean(t[key+"_B"] for t in part)))
    for scene in ("steady","tail"):
        for i in range(3):
            for key in SECTIONS+["full"]:
                if key=="full":
                    vals=[x for x in tables["timing"] if x["part"]=="all"]
                else:
                    vals=[x for x in tables["sections"] if x["name"]==key]
                a,b=[next(x for x in vals if x["job"]==str(i)+k and x["scene"]==scene) for k in "BN"]
                tables["pairs"].append(dict(group=i,scene=scene,name=key,delta_us=b["mean_us"]-a["mean_us"],
                                            delta_B=b["alloc_B"]-a["alloc_B"],
                                            **{k:(b[k]-a[k] if key=="full" else "")
                                               for k in ("host_us","engine_us","cycles","p99_us","cpu_us")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
