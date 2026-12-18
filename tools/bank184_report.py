"""Reconstruct the two ledger formats and correlate automatic host saves with production images."""
from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import json
import re
import struct

import bank184_runs as d
from record176_report import crc32c
from foundry181_report import nbt
from observe182_report import old,cli,write,check,read,runtime,HEADER,chunk,inventory,ledger,summary,SIZE,SUFFIX

STAGES=(("warm",0,64),("sparse",64,256),("full",256,512),("flip",512,640),
        ("late",640,799),("drain",799,800),("measured",64,800))


@lru_cache(None)
def group(k):
    if k<0 or k==799: return "empty"
    if 64<=k<256: return "sparse"
    if 512<=k<640: return "odd" if k%2 else "even"
    return "full"


@lru_cache(None)
def active(name):
    if name=="empty": return frozenset()
    if name=="sparse": return frozenset(range(0,SIZE,16))
    if name in ("even","odd"): return frozenset(range(int(name=="odd"),SIZE,2))
    return frozenset(range(SIZE))


@lru_cache(None)
def signature(previous,current):
    h=0
    for i in range(SIZE):
        take=int(i in active(current))
        give=int(i in active(previous))
        h=(h*1000003+31*(31*(31*i+give)+take)+take)&((1<<64)-1)
    return h if h<2**63 else h-2**64


def audit(rows):
    check(len(rows)==6400 and rows[0]["time"]%8==0,"clock")
    tick0=rows[0]["time"]
    elapsed=accepted=given=0
    for i,r in enumerate(rows):
        check(r["step"]==i+1 and r["time"]==tick0+i and r["active"]==SIZE and r["queue"]>=0,"time")
        check(elapsed<=r["begin"] and r["wall"]>0 and all(r[k]>=0 for k in
              ("cpu","alloc","host","world","driver","clock","publish")) and
              sum(r[k] for k in ("host","world","driver","clock","publish"))<=r["wall"],"charge")
        elapsed=r["begin"]+r["wall"]
        pulse=i//8
        wave=min(255,pulse+1)
        output=sum(max(0,min(128,wave-k)) for k in range(128))*781250
        check((r["wave"],r["production"])==(wave,output),"release")
        take=send=count=h=0
        if i%8==0:
            count=SIZE
            take=len(active(group(pulse)))
            send=len(active(group(pulse-1)))
            accepted+=take
            given+=send
            h=signature(group(pulse-1),group(pulse))
        check((r["inserted"],r["taken"],r["sent"],r["admitted"],r["delivered"],r["work"],r["records"])==
              (take,take,send,accepted,given,accepted-given,accepted-given),"stock")
        check((r["checks"],r["denied"],r["hash"],r["shortcuts"])==(count,0,h,0) and r["reads"]>=27*count,
              "observations")
    check(accepted==given==4546560,"throughput")


def unpack(path,dense):
    data=gzip.decompress(path.read_bytes())
    tag=nbt.compound(data)[b"data"][1][b"contents"][1][b"foundry"][1]
    kind,raw=tag[b"ledger"]
    check(kind==11 and len(raw)%4==0 and crc32c(raw[:-4])==int.from_bytes(raw[-4:],"big"),"checksum")
    if dense:
        v=struct.unpack(">"+str(len(raw)//4)+"I",raw)
        check(len(v)==10+SIZE//4+SIZE//32 and v[:4]==(0x43480444,SIZE,100000000,128),"dense format")
        by={}
        for i in range(SIZE):
            q=(v[9+i//4]>>(8*(i%4)))&255
            w=(v[9+SIZE//4+i//32]>>(i%32))&1
            check(w<=q<=128,"packed inventory")
            if q: by[i]=(q,w)
        state=(v[4],(v[5]<<32)+v[6],(v[7]<<32)+v[8])
    else:
        h,ids,cold=ledger(path)
        check(h[:3]==(SIZE,100000000,128) and ids==tuple(range(SIZE)),"sparse format")
        by={k:(x,w) for k,x,w in zip(cold[::3],cold[1::3],cold[2::3])}
        check(list(by)==sorted(cold[::3]),"address order")
        state=h[3:]
    return state,by,len(raw),len(data)


def inspect(path,j,rows,automatic):
    state,by,raw,body=unpack(path,j[-1]=="D")
    # Locate the exact cut by totals. Each admission wave has a distinct total, and the last drains.
    cuts=[r for r in rows[::8] if (r["wave"],r["admitted"],r["delivered"])==state]
    check(len(cuts)==1,"unknown saved generation")
    pulse=(cuts[0]["step"]-1)//8
    check((pulse<799)==automatic and by==dict.fromkeys(active(group(pulse)),(1,1)),"wrong saved slot")
    return dict(job=j,kind="automatic" if automatic else "stop",pulse=pulse+1,
                admitted=state[1],delivered=state[2],pending=len(by),array_B=raw,nbt_B=body,gzip_B=path.stat().st_size)


def physical(path):
    entities=chunk(path)
    for i in range(SIZE):
        count=479+64+192*(i%16==0)
        x,y,z=2+4*(i%4),i//64,(i//4)%16
        left,right=entities[x-1,y,z],entities[x+1,y,z]
        check(left[b"id"]==right[b"id"]==(8,b"minecraft:barrel") and not inventory(left),"inputs")
        check(inventory(right)=={k:("minecraft:stone",min(64,count-64*k))
                                 for k in range((count+63)//64)},"physical stock")


def observe(file,j,rows,tables):
    end=rows[-1]["begin"]+rows[-1]["wall"]
    count=0
    with gzip.open(file,"rt",encoding="ascii") as stream:
        for row in csv.DictReader(stream):
            kind=row["kind"]
            a,b,c,e,n=(int(row[k]) for k in ("start","file","written","end","bytes"))
            check(kind in ("save","storage") and 0<=a<=e,"callback")
            if kind=="storage" and n:
                check(a<=b<=c<=e,"file time")
            inside=a<end
            if inside and kind=="save": count+=1
            owner=next((r["step"] for r in rows if r["begin"]<=a<r["begin"]+r["wall"]),0)
            tables["io"].append(dict(job=j,kind=kind,inside=int(inside),step=owner,elapsed_ms=(e-a)/1e6,
                prep_ms=(b-a)/1e6 if n else 0,file_ms=(c-b)/1e6 if n else 0,bytes=n,finish_in_run=int(e<=end)))
    return count


def report(root,out):
    path=root/"runs"
    files=[j+ext for j in d.JOBS for ext in SUFFIX+["-io.csv.gz"]]
    files.extend(j+"-auto.dat" for j in d.JOBS if (path/(j+"-auto.dat")).is_file())
    meta=old.manifest(path,files)
    runtime(meta)
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["snapshot"],"schedule")
    costs={}
    tables=defaultdict(list)
    for j in d.JOBS:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:5]==HEADER and lines[-1]=="All dimensions are saved" and
              "input=4546560 output=4546560 pending=0" in lines[6] and lines[6].endswith("production=12800000000")
              and lines[7].startswith("Sprint completed"),"runtime")
        rows=read(path/(j+".csv.gz"))
        audit(rows)
        physical(path/(j+".bin"))
        count=observe(path/(j+"-io.csv.gz"),j,rows,tables)
        tables["disk"].append(inspect(path/(j+".dat"),j,rows,False))
        auto=path/(j+"-auto.dat")
        check(bool(count)==auto.is_file(),"automatic snapshot")
        if count: tables["disk"].append(inspect(auto,j,rows,True))
        gc=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,automatic=count,region_B=(path/(j+".bin")).stat().st_size,
            span_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,pause_ms=sum(gc),max_pause_ms=max(gc,default=0)))
        for name,a,b in STAGES:
            scan=rows[a*8:b*8]
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[v for i,v in enumerate(scan) if i%8])):
                result=summary(j,name,part,sample)
                costs[j,name,part]=result
                tables["timing"].append(result)
    for i in range(3):
        for name,_,_ in STAGES:
            for part in ("all","due","quiet"):
                a,b=[costs[str(i)+arm,name,part] for arm in "PD"]
                check(all(a[k]==b[k] for k in ("checks","taken","sent","inserted","reads")),"work")
                tables["pairs"].append(dict(pair=i,scene=name,part=part,
                    **{k:round(a[k]-b[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","world_us",
                        "publish_us","driver_us","cpu_us","alloc_B","over50")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
