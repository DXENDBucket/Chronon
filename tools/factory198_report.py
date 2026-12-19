"""Check every gate, transfer, machine wave and stored item in Demo 6's working factory."""
from collections import defaultdict
import math
from statistics import mean

import factory198_runs as d
from buildable194_report import ledger,chunk,inventory,integer,HEADER
from dirty189_report import old,check,cli,read,write,capacity,gaps,SUFFIX,signed,MASK


def audit(rows,j):
    check(len(rows)==768 and rows[0]["time"]%8==0 and rows[0]["begin"]==0,"capture")
    end=0
    for i,r in enumerate(rows):
        check((r["step"],r["time"])==(i+1,rows[0]["time"]+i) and r["begin"]>=end,"clock")
        check(r["wall"]==r["host"]+r["engine"] and r["wall"]>0 and
              min(r[k] for k in ("host","engine","alloc","cpu","queue"))>=0,"accounting")
        end=r["begin"]+r["wall"]
        w=i//8
        paid=min(w+1,80)
        shipped=min(max(w-2,0),80)
        check((r["stone"],r["slate"],r["coal"],r["bricks"],r["deep"])==
              (16*paid,16*paid,32*paid,16*shipped,16*shipped),"conservation")
        check(r["records"]==r["active"]==32*int(w<82),"in flight")
        fold=0
        if i%8==0:
            # Before port 0, up to two pieces in machines plus a finished brick.
            left=min(w,80)-min(max(w-3,0),80)
            for port in range(64):
                line=99999999-port%32
                material=1+port%2
                out=material if port<32 and 3<=w<83 else 0
                take=(material if port<32 else 3) if w<80 else 0
                before=left if port<32 else paid-shipped
                after=before-int(out!=0)+int(take!=0)
                fold=(fold*1000003+31*(31*(31*port+line)+out)+take+1009*before+1013*after)&MASK
        check((r["checks"],r["hash"])==(64*int(i%8==0),signed(fold)),f"event {i}")
    check((end>36_000_000_000)==j.endswith("P"),"cadence")


def disk(path,j):
    paid,roads,stock=ledger(path/(j+".dat"))
    check(paid==(1280,1280,2560,1280,1280) and not stock,"ledger")
    check(roads==tuple((i,*d.dock(i),99999999-i%32) for i in range(64)),"routes")
    boxes=chunk(path/(j+".bin"))
    for i in range(64):
        x,y,z=d.dock(i)
        item="minecraft:deepslate_bricks" if i%2 else "minecraft:stone_bricks"
        target={0:(item,64),1:(item,16)}
        def box(dx,dy,items,kind=b"minecraft:barrel"):
            cell=boxes[x+dx,y+dy,z]
            check(cell[b"id"]==(8,kind) and inventory(cell)==items,f"physical {i} {dx} {dy}")
        box(-1,0,{})
        drain=i<32 and i%4<2
        box(1,0,target if i<32 and not drain else {})
        if drain:
            box(1,-1,{},b"minecraft:hopper")
            box(1,-2,target)
        check(integer(boxes[x+2,y,z],b"OutputSignal")==int(i<32 and not drain),"signal")
    return dict(job=j,raw=paid[0]+paid[1],fuel=paid[2],bricks=paid[3],slate=paid[4],
                collected=1280,in_output=1280,pending=0,ports=len(roads))


def timing(j,name,part,sample):
    clocks=sorted(r["wall"] for r in sample)
    n=len(sample)
    debt=peak=0
    for r in sample:
        debt=max(0,debt+r["wall"]-50000000)
        peak=max(peak,debt)
    return dict(job=j,scene=name,part=part,n=n,mean_us=mean(clocks)/1000,
                **{f"p{p}_us":clocks[math.ceil(n*p/100)-1]/1000 for p in (50,95,99)},
                max_us=clocks[-1]/1000,over50=sum(t>50000000 for t in clocks),
                over50_pct=100*sum(t>50000000 for t in clocks)/n,
                **{k+"_us":mean(r[k] for r in sample)/1000 for k in ("host","engine","cpu")},
                alloc_B=mean(r["alloc"] for r in sample),peak_MiB=max(r["heap"] for r in sample)/2**20,
                queue=max(r["queue"] for r in sample),queue_end=sample[-1]["queue"],
                peak_debt_ms=peak/1e6,end_debt_ms=debt/1e6,checks=sum(r["checks"] for r in sample))


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,[j+k for j in d.JOBS for k in SUFFIX])
    check(m["sources"]==d.sources() and m["jobs"]==d.JOBS and m["snapshot"] and m["flags"]==d.lab.FLAGS,"trial")
    tables=defaultdict(list)
    for j in d.JOBS:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:6]==HEADER and "ports=64 in=0,0,0 out=0,0" in lines[6] and
              "LIVE measured 768" in lines and lines[-1]=="All dimensions are saved" and
              any("ports=64 in=1280,1280,2560 out=1280,1280 active=0 records=0 players=0" in l for l in lines) and
              any(l.startswith("Sprint completed") for l in lines)==j.endswith("S"),"lifecycle")
        rows=read(path/(j+".csv.gz"))
        audit(rows,j)
        tables["stock"].append(disk(path,j))
        for name,l,h in (("warm",0,128),("steady",128,640),("drain",640,768),("measured",128,768)):
            scan=rows[l:h]
            tables["cadence"].append(gaps(j,name,scan))
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[r for i,r in enumerate(scan) if i%8])):
                tables["timing"].append(timing(j,name,part,sample))
        for k in range(6):
            tables["capacity"].append(capacity(j,str(k),rows[k*128:(k+1)*128]))
    write(tables,out)


if __name__=="__main__":
    cli(report)
