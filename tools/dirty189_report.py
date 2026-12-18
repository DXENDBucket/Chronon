"""Verify pre-transfer, transient and restored views against an independent slot model."""
from collections import defaultdict
from functools import lru_cache
import re
from statistics import mean

import dirty189_runs as d
from direct186_report import gaps
from viewers185_report import (cli,write,check,read,old,runtime,SUFFIX,HEADER,capacity,disk,
                               SIZE,summary,MASK,signed,ports,digest)

STAGES=("warm","32","64","one","cluster","stride","dense","opaque")
FANS=(1,32,64,3,3,3,3,3)
MOVES=(0,0,0,1,256,256,4096,1)


@lru_cache(None)
def expected(pulse,scene):
    # After k completed waves, bucket i has received one unit for each
    # completed previous deposit whose group was i mod 8.
    base=[(pulse+7-i%8)//8 for i in range(SIZE)]
    def checksum(values,limit):
        h=0
        for count in values:
            h=(31*h+2*count+(count>=limit))&MASK
        return h
    moved=base.copy()
    for pair in range(MOVES[scene]):
        source=pair*(32 if scene==5 else 2)
        moved[source]-=1
        moved[source+1]+=1
    check(min(moved)>=0 and max(moved)<=64 and sum(moved)==sum(base),"conservation")
    middle=checksum(moved,2) if FANS[scene]>1 else 0
    if not MOVES[scene]:
        return digest(pulse,FANS[scene]),signed(middle)
    a=checksum(base,1)
    answer=((a*1000003+middle+1)*1000003+checksum(base,3)+2)&MASK
    check(signed(answer)!=digest(pulse,3),"invisible intermediate")
    return signed(answer),signed(middle)


def audit(rows,arm):
    check(len(rows)==1024 and rows[0]["time"]%8==0,"alignment")
    tick0=rows[0]["time"]
    end=0
    for i,r in enumerate(rows):
        scene=i//128
        fan=FANS[scene]
        changes=MOVES[scene]
        pulse=i//8
        due=i%8==0
        give=1024*int(pulse>0 and due)
        take=1024*int(pulse<127 and due)
        queries=dict(R=fan*SIZE,S=(3 if changes else 1)*SIZE,
                     I=(SIZE if not i else give)+(2*SIZE if scene==7 else 4*changes),
                     D=SIZE*int(i==0)+2*SIZE*int(scene==7))[arm]
        check((r["step"],r["time"],r["active"],r["subscribers"])==(i+1,tick0+i,SIZE,fan),"phase")
        check(end<=r["begin"] and r["wall"]>0 and min(r[k] for k in ("cpu","alloc","queue"))>=0,"span")
        times=[r[k] for k in ("host","world","driver","clock","publish","view_ns","move_ns")]
        check(min(times)>=0 and sum(times)<=r["wall"],"double count")
        end=r["begin"]+r["wall"]
        check((r["wave"],r["production"])==(pulse+1,(pulse+1)*100000000),"release")
        check((r["inserted"],r["taken"],r["sent"],r["admitted"],r["delivered"],r["work"],r["records"])==
              (take,take,give,min(127,pulse+1)*1024,pulse*1024,1024*(pulse<127),1024*(pulse<127)),"transfer")
        check(r["hash"]==(ports(pulse) if due else 0) and r["checks"]==SIZE*int(due) and
              r["denied"]==r["shortcuts"]==0,"order")
        check((r["answer"],r["intermediate"])==expected(pulse,scene),f"observation {i}")
        check((r["queries"],r["edits"])==(queries,4*changes),"invalidations")
        check(r["reads"]==27*queries+27*SIZE*int(due)+3*take+2*give+8*changes,"slot reads")


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+k for j in d.JOBS for k in SUFFIX])
    runtime(meta)
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["snapshot"],"schedule")
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved" and
              "input=130048 output=130048 pending=0" in lines[6] and lines[6].endswith("production=12800000000")
              and lines[7].startswith("Sprint completed"),"runtime")
        rows=read(path/(j+".csv.gz"))
        audit(rows,j[-1])
        disk(path,j)
        gc=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,pause_ms=sum(gc),max_pause_ms=max(gc,default=0),
            span_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,region_B=(path/(j+".bin")).stat().st_size))
        for k,fan in enumerate(FANS):
            name=STAGES[k]
            scan=rows[k*128:(k+1)*128]
            tables["capacity"].append(capacity(j,name,scan))
            tables["cadence"].append(gaps(j,name,scan))
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[v for i,v in enumerate(scan) if i%8])):
                result=summary(j,name,part,sample)
                result.update(view_us=mean(t["view_ns"] for t in sample)/1000,
                              move_us=mean(t["move_ns"] for t in sample)/1000,
                              edits=sum(t["edits"] for t in sample),queries=sum(t["queries"] for t in sample),consumed=len(sample)*SIZE*fan)
                costs[j,name,part]=result
                tables["timing"].append(result)
    for i in range(4):
        for name in STAGES[1:]:
            for part in ("all","due","quiet"):
                for a,b in ("RS","SI","RI","ID","SD","RD"):
                    x,y=[costs[str(i)+z,name,part] for z in (a,b)]
                    check(all(x[k]==y[k] for k in ("checks","taken","sent","consumed","inserted","edits")),"work")
                    tables["pairs"].append(dict(pair=i,scene=name,part=part,contrast=a+"-"+b,
                        **{k:round(x[k]-y[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","world_us",
                            "view_us","move_us","cpu_us","alloc_B","over50","reads")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
