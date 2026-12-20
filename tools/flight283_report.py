"""Compare like-for-like widths. Keep vanilla physics and empty-scan controls separate."""
from collections import defaultdict
import json
import math
import flight283_runs as d
from ground277_report import old,proofs,extras,check,cli,prior
from contact280_report import account,cases,rows,LIMITS

PAIRS=[("0BM","1BM"),("2BM","3BM"),("4BM","5BM"),("6BM","7BM"),("8EM","9EM")]
FAMILIES={"fixed":PAIRS[:3],"ordinary":PAIRS[3:4],"empty":PAIRS[4:]}


def audit(tables,j,path,result):
    old.audit(tables,j,path,result,expected_inline=False)
    proofs(tables,j,path,enabled=d.layer(j),monitor=False)
    if d.depth(j):
        manifest=json.loads((path/"manifest.json").read_bytes())
        check(all(f"region/r.{x}.{z}.mca" not in manifest["snapshot"] for x,z in d.REMOTE),"new world")
        data=old.prev.read(path/f"{j}-window.csv.gz")
        d.validate(data,j)
        for v in data:tables["window"].append(dict(job=j,**v))


def work_windows(tables,root,jobs):
    active={}
    for j in jobs:
        def read(k):return old.prev.read(root/"runs"/f"{j}-{k}.csv.gz")
        active[j]=prior.split(read("loop"),read("cover"))
        tail=read("tail247")
        check(len(tail)==768,"recovery")
        for start in range(0,768,128):
            part=tail[start:start+128]
            tables["tail"].append(dict(job=j,start=start+1,end=start+128,alloc=sum(r["alloc"] for r in part),
                  peak=max(r["alloc"] for r in part),span=sum(r["span"] for r in part)))
        for idx in range(6):
            data=active[j][128*idx:128*(idx+1)]
            work=[sum(r["work"] for r in data[i:i+32]) for i in range(0,128,32)]
            tables["budget"].append(dict(job=j,phase=idx,**{f"block{k}":t for k,t in enumerate(work)},
                over=sum(t>1_600_000_000 for t in work),sustained=int(min(work)>1_600_000_000),
                no_unload=sum(r["submitted"]>=10000 and not r["unloading"] for r in data),
                **{k:sum(r[k] for r in data) for k in ("submitted","unloading","simulated","sent","work")}))
    return active


def summarize(tables,root,out):
    data=list(cases(out))
    check(len(data)==7*len(d.JOBS),"all attempts")
    active=work_windows(tables,root,d.JOBS)
    after=rows(out,"after")
    coverage={(r["job"],int(r["x"])):r for r in rows(out,"cells")}
    for study,pairs in FAMILIES.items():
        all_jobs={j for pair in pairs for j in pair}
        subset=[r for r in data if r["job"] in all_jobs]
        parts=defaultdict(list)
        account(parts,subset,"arm",lambda r:int(r["job"][0])%2)
        for name,output in parts.items():
            tables[name].extend(dict(study=study,**v) for v in output)
        for a,b in pairs:
            check((d.layer(a)==d.layer(b) and (d.depth(a),d.depth(b))==(1,32))
                  if study!="empty" else (d.depth(a)==d.depth(b)==0 and not d.layer(a) and d.layer(b)),
                  "mixed treatment")
            for x in range(32,225,32):
                left,right=[[v for v in subset if v["job"]==j and v["x"]==x][0] for j in (a,b)]
                check(all(r["saved"]==int(r["effect"]>=0) for r in (left,right)),"action")
                tables["paired"].append(dict(study=study,control=a,test=b,x=x,
                    control_status=left["status"],test_status=right["status"],
                    control_effect=left["effect"],test_effect=right["effect"],
                    delta_get=right["get_ns"]-left["get_ns"],delta_send=right["send"]-left["send"],
                    delta_packet=right["packet"]-left["packet"],change=right["saved"]-left["saved"]))
        for arm in (0,1):
            jobs=[pair[arm] for pair in pairs]
            trials=[v for v in subset if v["job"] in jobs]
            windows=[v for v in tables["window"] if v["job"] in jobs and (v["rx"],v["rz"]) in d.REMOTE]
            loops=[r for j in jobs for r in active[j]]
            n=len(loops)
            elapsed=sorted(r["work"] for r in loops)
            cost={k:sum(r[k] for r in loops) for k in prior.FIELDS+prior.COUNTS}
            check(n==len(jobs)*768 and len(trials)==7*len(jobs) and
                  len(windows)==(0 if study=="empty" else len(jobs)*14),"coverage")
            def q(p):return elapsed[math.ceil(p*n)-1]
            def total(key):return sum(v[key] for v in trials)
            limits={f"by{t}":sum(0<=v["effect"]<=t*1_000_000 for v in trials) for t in LIMITS}
            tables["groups"].append(dict(study=study,arm=arm,depth=d.depth(jobs[0]),layer=int(d.layer(jobs[0])),
                n=n,mean_ms=sum(elapsed)/n/1e6,p50_ms=q(.5)/1e6,p95_ms=q(.95)/1e6,
                p99_ms=q(.99)/1e6,max_ms=elapsed[-1]/1e6,over50=sum(t>50_000_000 for t in elapsed),
                attempts=len(trials),saved=total("saved"),**limits,
                awaiting=sum(v["status"]=="awaiting" for v in trials),
                departed=sum(v["status"]=="reach" for v in trials),
                reads=sum(int(coverage[r["job"],r["x"]]["served"]) for r in trials),
                get_ns=total("get_ns"),to_publish=total("to_publish"),gap=total("stage_gap"),
                to_send=total("to_send"),to_apply=total("to_apply"),to_packet=total("to_packet"),
                remote_visits=sum(v["done"] for v in windows),region_ns=sum(v["elapsed"] for v in windows),
                tail_B=sum(int(r["alloc"]) for r in after if r["job"] in jobs),**cost))


def report(root,out):
    jobs=d.JOBS
    files=[*extras(jobs),*(f"{j}-window.csv.gz" for j in jobs if d.depth(j))]
    old.prev.report(root,out,d,lambda _:[],files,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,283,{j:root/"runs" for j in jobs},PAIRS)
    old.vertical(root,out,jobs)
    # Window counters were checked from the raw receipts in audit, then serialized.
    tables["window"]=[{k:(val if k=="job" else int(val)) for k,val in row.items()} for row in rows(out,"window")]
    summarize(tables,root,out)
    del tables["window"]
    old.prev.write(tables,out)


if __name__=="__main__":cli(report)
