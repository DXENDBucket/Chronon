"""Recompute the audited short path and paired full-loop windows from raw paid runs."""
from collections import defaultdict
import re
import uniform231_runs as d
import cover219_report as r
from cover219_report import check,cli,read,write


def one(path,j):
    mode=d.MODES[j[1]]
    lines=(path/(j+"-pack.txt")).read_text().splitlines()
    check(sorted(lines)==sorted(["PACK measured "+mode]+
        (["PACK installed "+mode] if mode!="off" else [])+
        (["PACK array 16400 272"] if mode=="verify" else [])),"pack hooks")
    result=r.one(path,j,quiet=mode!="verify")
    counts=[]
    if mode=="verify":
        counts=read(path/(j+"-uniform231.csv.gz"))
        check(len(counts)==768 and all(t["step"]==i and min(t.values())>=0 and
            t["checks"]==t["blocks"]+t["biomes"] for i,t in enumerate(counts,1)),"mux")
        check(all(sum(t[k] for t in counts)>0 for k in ("blocks","biomes","mixed")),"paths")
    return result,counts


def windows(loop):
    check(len(loop)==768,"length")
    for key,data in [("all",loop),("moves",loop[128:]),*[(str(i),loop[i:i+128]) for i in range(0,768,128)]]:
        us=[(t["span"]-t["idle"]-t["yield_ns"])/1000 for t in data]
        yield dict(window=key,n=len(us),sum_us=sum(us),over=sum(x>50000 for x in us),
            max_us=max(us),worst=data[us.index(max(us))]["step"],alloc=sum(t["alloc"] for t in data),
            queue=max(t["queued"] for t in data),**{k:sum(t[k+"_ns"] for t in data)/1000
                                                      for k in ("task","unload","chunks","save")})


def report(root,out):
    path=root/"runs"
    tables=defaultdict(list)
    files=[p for p in r.names(d.JOBS) if not p.endswith("-cover.csv.gz") or p.startswith("0VT-")]
    files.extend(j+"-pack.txt" for j in d.JOBS)
    files.append("0VT-uniform231.csv.gz")
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    base={}
    for j in d.JOBS:
        result,counts=one(path,j)
        r.summarize(tables,j,result)
        for p,t in zip(counts,result[1]):
            tables["checked"].append(dict(**p,array_B=16400*p["blocks"]+272*p["biomes"],allocated=t["alloc"]))
        gc=(path/(j+"-gc.txt")).read_text()
        pauses=[float(s) for s in re.findall(r"Pause [^\r\n]*? ([0-9.]+)ms",gc)]
        tables["process"].append(dict(job=j,pauses=len(pauses),pause_ms=sum(pauses),max_ms=max(pauses,default=0)))
        for row in windows(result[1]):
            base[j,row["window"]]=row
            tables["windows"].append(dict(job=j,**row))
    for i in range(3):
        for k in ("all","moves","0","128","256","384","512","640"):
            b,l=(base[f"{i}{a}T",k] for a in "BL")
            tables["delta"].append(dict(pair=i,window=k,
                **{c:l[c]-b[c] for c in ("sum_us","alloc","over","max_us","task","unload","chunks","save")},
                change_pct=(l["sum_us"]/b["sum_us"]-1)*100))
    write(tables,out)


if __name__=="__main__":
    cli(report)
