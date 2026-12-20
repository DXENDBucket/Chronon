"""Check every logged request against the completed simulation and against the client's own receipts."""
from qa_pointer import sources_match
from collections import defaultdict
import json
import re
import traffic213_runs as d
import bin212_report as b
from bin212_report import check,read,write,cli,f


def seed(path):
    b.audit(read(path/"seedGI.csv.gz"),"seedGI")
    return b.disk(path,"seedGI")


def inspect(j,log,client,rows):
    lines=log.splitlines()
    check(lines.count("READY 520")==1 and lines.count("LIVE measured 768")==1 and
          lines.index("READY 520")<lines.index("LIVE measured 768"),"timeline")
    if j[-1] in "OC":
        who="ChrononTest" if j[-1]=="O" else "Menu"
        check("Setting user: "+who in client and ("Connecting to 127.0.0.1" in client)==(who!="Menu"),"window")
    if j[-1]!="O":
        check("REQUEST" not in log and "ChrononTest" not in log,"unexpected player")
        return []
    check(lines.index("ChrononTest joined the game")<
          lines.index("Teleported ChrononTest to 12.500000, -60.000000, 3.500000")<
          lines.index("LIVE measured 768")<lines.index("ChrononTest left the game"),"near")
    requests=re.findall(r"LIVE reply "+d.REPLY+r"(\d+,\d+,\d+)\nREQUEST (\d+) (\d+) (\d+) (true|false)",log)
    receipts=re.findall(r"\[Chronon\] "+d.REPLY+r"(\d+,\d+,\d+)",client)
    check(len(requests)==log.count("REQUEST ")==26 and [x[0] for x in requests]==receipts,"replies")
    seen=[]
    for i,(reply,tick,n,elapsed,frame) in enumerate(requests):
        check(int(elapsed)>0,"timer")
        n,tick=int(n),int(tick)
        if i==0: check(n==0 and tick<rows[0]["time"],"opening")
        elif i==25: check(n==768 and tick>=rows[-1]["time"],"closing")
        else:
            check(seen[-1]["step"]<n<768 and tick==rows[n-1]["time"],"step")
        taken=min(80,(n+7)//8)
        stock=320-4*taken
        check(reply==(f"{stock},0,512" if stock else "0,0,0"),"observable stock")
        seen.append(dict(job=j,request=i,time=tick,step=n,stone=stock,inside=int(frame=="true"),ns=int(elapsed)))
    check(len({x["stone"] for x in seen})>=18,"live series")
    return seen


def one(path,j):
    online=j.endswith("O")
    raw=(path/(j+".txt")).read_text()
    check(raw.splitlines()[:8]==b.v.HEADER and raw.splitlines()[-1]=="All dimensions are saved" and
          ("Sprint completed" in raw)==j.endswith("S") and
          "cells=128 put=20480,20480 pick=0,0" in raw and
          "cells=0 put=20480,20480 pick=20480,20480" in raw,"lifecycle")
    rows=read(path/(j+".csv.gz"))
    b.audit(rows,"GQ",int(online))
    check((rows[-1]["begin"]>36_000_000_000)==(not j.endswith("S")),"cadence")
    log=(path/(j+"-timing.txt")).read_text()
    client=(path/(j+"-client.txt")).read_text() if j[-1] in "OC" else ""
    return rows,b.disk(path,j,"GQ"),inspect(j,log,client,rows)


def report(root,out):
    path=root/"runs"
    files=[j+s for j in ["seedGI",*d.JOBS] for s in (*f.SUFFIX,"-south.bin")]
    files.extend(j+"-timing.txt" for j in d.JOBS)
    files.extend(j+"-client.txt" for j in d.JOBS if j[-1] in "OC")
    meta=f.old.manifest(path,files)
    demo=json.loads((b.d.q.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(meta["jobs"]==d.JOBS and sources_match(meta["sources"],d.sources()) and meta["snapshot"] and
          meta["flags"]==d.lab.FLAGS and all(meta["server"].get(k)==v for k,v in demo["server"].items()
                                           if k!="chronon.jar"),"inputs")
    tables=defaultdict(list)
    tables["stock"].append(seed(path))
    for j in d.JOBS:
        clients={"O":["ChrononTest"],"C":["Menu"]}.get(j[-1],[])
        check(meta["clients"][j]=={who:demo["client"] for who in clients},"client")
        rows,stock,seen=one(path,j)
        tables["stock"].append(stock)
        tables["requests"].extend(seen)
        b.measure(tables,j,rows)
        for name,r in (("all",rows),("steady",rows[128:640])):
            covered=[i for i in seen[1:-1] if r[0]["step"]<=i["step"]<=r[-1]["step"]]
            outside=sum(i["ns"] for i in covered if not i["inside"])
            wall=sum(t["wall"] for t in r)
            span=r[-1]["begin"]+r[-1]["wall"]-r[0]["begin"]
            tables["access"].append(dict(job=j,scene=name,n=len(r),calls=len(covered),
                outside=sum(1-i["inside"] for i in covered),outside_us=outside/1000,
                per_tick_us=outside/1000/len(r),work_us=(wall+outside)/len(r)/1000,span_ms=span/1e6))
    for phase in ("all","steady"):
        for group in range(3):
            pairs={r["job"][-1]:r for r in tables["timing"] if r["scene"]==phase and
                   r["part"]=="all" and r["job"].startswith(str(group))}
            for before,after in ("SB","BC","CO","BO"):
                first,last=pairs[before],pairs[after]
                deltas={k:last[k]-first[k] for k in ("mean_us","p99_us","host_us","engine_us",
                                                    "cpu_us","alloc_B","cycles")}
                tables["pairs"].append(dict(group=group,scene=phase,before=before,after=after,
                                             ratio=last["mean_us"]/first["mean_us"],**deltas))
    write(tables,out)


if __name__=="__main__":
    cli(report)
