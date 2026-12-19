"""Count actual adapter calls, check transferred slots and isolate due ticks."""
from collections import defaultdict
from statistics import mean
import re

import bound192_runs as d
import dirty189_report as ref
from dirty189_report import check, cli, FANS, STAGES, SIZE


def audit(rows,j):
    ref.audit(rows,"I")
    calls(rows,int(j[-1]=="B"))


def calls(rows,bound):
    for r in rows:
        take=r["taken"]
        sent=r["sent"]
        edits=r["edits"]
        checks=r["checks"]
        expected=r["queries"]+checks+3*take+2*sent+2*edits
        image=4*(11+SIZE+3*r["records"]) if checks else 0
        check((r["bound"],r["lookups"],r["sets"],r["holds"],r["image_B"])==
              (bound,expected,2*take+sent+edits,checks,image),"adapter")


def collect(root,out,module,verify,groups):
    path=root/"runs"
    jobs=module.JOBS
    meta=ref.old.manifest(path,[j+k for j in jobs for k in ref.SUFFIX])
    ref.runtime(meta)
    check(meta["sources"]==module.sources() and meta["jobs"]==jobs and meta["snapshot"],"schedule")
    tables=defaultdict(list)
    costs={}
    for j in jobs:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:5]==ref.HEADER and lines[-1]=="All dimensions are saved" and
              "input=130048 output=130048 pending=0" in lines[6] and lines[6].endswith("production=12800000000")
              and "players=0 mode=scan " in lines[6] and
              (lines[7].startswith("Sprint completed")==(j[0]!="P")),"lifecycle")
        rows=ref.read(path/(j+".csv.gz"))
        verify(rows,j)
        ref.disk(path,j)
        gc=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,pause_ms=sum(gc),max_pause_ms=max(gc,default=0),
            span_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,region_B=(path/(j+".bin")).stat().st_size))
        for k,name in enumerate((*STAGES,"measured")):
            scan=rows[k*128:(k+1)*128] if name!="measured" else rows[128:]
            if name!="measured":
                tables["capacity"].append(ref.capacity(j,name,scan))
            tables["cadence"].append(ref.gaps(j,name,scan))
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[v for i,v in enumerate(scan) if i%8])):
                result=ref.summary(j,name,part,sample)
                result.update(view_us=mean(t["view_ns"] for t in sample)/1000,
                              move_us=mean(t["move_ns"] for t in sample)/1000,
                              consumed=sum(t["subscribers"]*SIZE for t in sample))
                for key in ("edits","queries","sets","holds","lookups","image_B","reuse","signals","clear"):
                    if key in sample[0]:
                        result[key]=sum(t[key] for t in sample)
                costs[j,name,part]=result
                tables["timing"].append(result)
    for key,a,b in groups:
        for name in (*STAGES[1:],"measured"):
            for part in ("all","due","quiet"):
                x,y=[costs[z,name,part] for z in (a,b)]
                check(all(x[k]==y[k] for k in ("checks","taken","sent","consumed","inserted","edits","sets","image_B")),"work")
                tables["pairs"].append(dict(pair=key,scene=name,part=part,contrast=a+"-"+b,
                    **{k:round(x[k]-y[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","world_us",
                        "view_us","move_us","cpu_us","alloc_B","over50","reads","lookups","holds")}))
    ref.write(tables,out)


def report(root,out):
    collect(root,out,d,audit,[(i,f"{i}A",f"{i}B") for i in range(3)])


if __name__=="__main__":
    cli(report)
