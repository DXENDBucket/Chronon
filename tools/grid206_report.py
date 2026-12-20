"""Independent ordered wave oracle and multi-chunk disk check for 64 to 1024 survival ports."""
from qa_pointer import sources_match
from collections import defaultdict
import json
import re
from statistics import mean
import grid206_runs as d
import factory198_report as f
import network202_report as n
from factory198_report import cli,check,write,read,MASK,signed,integer,inventory


def audit(rows,j,count):
    check(len(rows)==768 and rows[0]["time"]%8==0 and rows[0]["begin"]==0,"capture")
    end=0
    lines=count//2
    for i,r in enumerate(rows):
        check((r["step"],r["time"])==(i+1,rows[0]["time"]+i) and r["begin"]>=end,"clock")
        check(r["wall"]==r["host"]+r["engine"] and r["wall"]>0 and r["cycles"]>0 and
              0<=r["topology"]<=r["engine"] and min(r[k] for k in ("host","alloc","cpu","queue"))>=0,"accounting")
        check(r["players"]==int(j.endswith("O")),"player")
        end=r["begin"]+r["wall"]
        w=i//8
        paid=min(w+1,80)
        shipped=min(max(w-2,0),80)
        check((r["stone"],r["slate"],r["coal"],r["bricks"],r["deep"])==
              (lines//2*paid,lines//2*paid,lines*paid,lines//2*shipped,lines//2*shipped),"conservation")
        check(r["records"]==r["active"]==lines*int(w<82),"in flight")
        fold=0
        due=int(i%8==0)
        if due:
            left=min(w,80)-min(max(w-3,0),80)
            for port in range(count):
                line=port%lines
                material=1+line%2
                out=material if port<lines and 3<=w<83 else 0
                take=(material if port<lines else 3) if w<80 else 0
                before=left if port<lines else paid-shipped
                after=before-int(out!=0)+int(take!=0)
                fold=(fold*1000003+31*(31*(31*port+line)+out)+take+1009*before+1013*after)&MASK
        check((r["checks"],r["hash"])==(count*due,signed(fold)),f"event {i}")
        groups=count//8*due
        check((r["groups"],r["copper"],r["probes"],r["stateCalls"])==
              (groups,groups*29,groups*147,due*(count+lines)),"cables")
        check((r["taken"],r["sent"],r["blocked"],r["offline"],r["cancelled"])==
              (count*due*int(w<80),lines*due*int(3<=w<83),0,0,0),"ports")
        check(r["payload"]==(64+24*count+32*r["records"])*due*int(w<83),"image")
    check((end>36_000_000_000)==(not j.endswith("S")),"cadence")


def disk(path,j,count,flat=False):
    lines=count//2
    paid,roads,stock=n.ledger(path/(j+".dat"))
    if flat:
        check(count==64 and paid==(1280,672,2080,1280,648) and
              stock==tuple((i,16,0,0,0,0,0,3) for i in range(3,32,4)),"retained")
    else:
        check(paid==(40*lines,40*lines,80*lines,40*lines,40*lines) and not stock,"ledger")
    check(roads==tuple((i,*d.dock(count,i,flat),i%lines,3 if i<lines else 1) for i in range(count)),"routes")
    boxes=f.chunk(path/(j+".bin"))
    root=n.nbt.compound(n.nbt.decode((path/(j+"-south.bin")).read_bytes()))
    check((integer(root,b"xPos"),integer(root,b"zPos"))==(0,1),"adjacent")
    for e in root[b"block_entities"][1][1]:
        key=tuple(integer(e,k) for k in (b"x",b"y",b"z"))
        check(key not in boxes,"duplicate")
        boxes[key]=e
    for i in range(count):
        x,y,z=d.dock(count,i,flat)
        item="minecraft:deepslate_bricks" if i%2 else "minecraft:stone_bricks"
        target={0:(item,64),1:(item,16)}
        def box(dx,dy,items,kind=b"minecraft:barrel"):
            cell=boxes[x+dx,y+dy,z]
            check(cell[b"id"]==(8,kind) and inventory(cell)==items,f"physical {i} {dx} {dy}")
        if flat and i%4==3:
            if i<lines:
                check(integer(boxes[x-2,y,z],b"OutputSignal")==1,"upstream")
                box(-1,0,{0:("minecraft:cobbled_deepslate",60),1:("minecraft:cobbled_deepslate",16)})
                target={0:(item,1)}
            else:
                box(-1,0,{0:("minecraft:coal",44),1:("minecraft:coal",16)})
        else:
            box(-1,0,{})
        drain=i<lines and i%4<2
        box(1,0,target if i<lines and not drain else {})
        if drain:
            box(1,-1,{},b"minecraft:hopper")
            box(1,-2,target)
        check(integer(boxes[x+2,y,z],b"OutputSignal")==int(i<lines and not drain),"signal")
    return dict(job=j,raw=paid[0]+paid[1],fuel=paid[2],bricks=paid[3],slate=paid[4],
                collected=40*lines,in_output=paid[3]+paid[4]-40*lines,pending=paid[0]+paid[1]-paid[3]-paid[4],ports=len(roads))


def coupled(path):
    j="64-0S"
    rows=read(path/(j+".csv.gz"))
    check(len(rows)==768,"flat length")
    for i,r in enumerate(rows):
        check(r["checks"]==64*int(i%8==0) and r["cancelled"]==8*int(i>=32 and i%8==0)
              and r["offline"]==0 and r["probes"]==1176*int(i%8==0),"flat veto")
        w=i//8
        check(r["blocked"]==8*int(i%8==0 and w>=20) and r["records"]==(32 if w<82 else 8)
              and r["active"]==24*int(w<82)+8*int(w<6),"fuel backpressure")
        if i%8: continue
        fold=0
        for port in range(64):
            line=port%32
            material=1+line%2
            out=material if port<32 and 3<=w<83 else 0
            take=(material if port<32 else 3) if w<80 else 0
            before=min(w,80)-min(max(w-3,0),80) if port<32 else min(w+1,80)-min(max(w-2,0),80)
            if line%4==3 and w>=4:
                before=min(w,20)-1
                if port<32: out=take=-1
                else: take=3 if w<20 else -3
            after=before-int(out>0)+int(take>0)
            fold=(fold*1000003+31*(31*(31*port+line)+out)+take+1009*before+1013*after)&MASK
        check(r["hash"]==signed(fold),"feedback event")
    stock=disk(path,j,64,True)
    return dict(ports=64,first_veto=33,vetoed=8,paid_raw=stock["raw"],fuel=stock["fuel"],
                delivered=stock["bricks"]+stock["slate"],retained_product=stock["pending"],retained_fuel=128)


def one(path,j):
    count=int(j.split("-")[0])
    online=int(j.endswith("O"))
    log=(path/(j+".txt")).read_text().splitlines()
    initial=f"ports={count} in=0,0,0 out=0,0"
    c=20*count
    final=f"ports={count} in={c},{c},{2*c} out={c},{c} active=0 records=0 players={online}"
    check(log[:7]==n.HEADER and initial in log[7] and "LIVE measured 768" in log and
          log[-1]=="All dimensions are saved" and any(final in t for t in log) and
          any(t.startswith("Sprint completed") for t in log)==j.endswith("S"),"lifecycle")
    if online:
        check(log.index("ChrononTest joined the game")<log.index("LIVE measured 768")<
              log.index("ChrononTest left the game"),"connected")
        client=(path/(j+"-client.txt")).read_text()
        check("Setting user: ChrononTest" in client and "[Chronon] #0 @ 1,1,1" in client,"response")
    rows=read(path/(j+".csv.gz"))
    audit(rows,j,count)
    return rows,disk(path,j,count)


def report(root,out):
    path=root/"runs"
    m=f.old.manifest(path,[j+k for j in d.JOBS for k in (*f.SUFFIX,"-south.bin")]+
                     [j+"-client.txt" for j in d.JOBS if j.endswith("O")])
    check(sources_match(m["sources"],d.sources()) and m["jobs"]==d.JOBS and set(m["snapshot"])=={"64","512","1024"}
          and m["flags"]==d.lab.FLAGS and set(m["clients"])=={j for j in d.JOBS if j.endswith("O")},"trial")
    demo=json.loads((d.n.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(all(v==demo["client"] for v in m["clients"].values()),"vanilla client")
    check(all(m["server"].get(k)==v for k,v in demo["server"].items() if k!="chronon.jar"),"demo runtime")
    tables=defaultdict(list)
    tables["feedback"].append(coupled(d.EXP/"coupled"))
    for j in d.JOBS:
        rows,stock=one(path,j)
        tables["stock"].append(stock)
        gc=[float(v) for v in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,pauses=len(gc),gc_ms=sum(gc),max_gc_ms=max(gc,default=0)))
        for r in rows:
            if r["wall"]>=5_000_000 or r["alloc"]>=4_000_000 or r["queue"]:
                tables["spikes"].append(dict(job=j,**{k:r[k] for k in
                    ("step","time","begin","wall","host","engine","topology","alloc","cycles","queue","checks")}))
        for name,l,h in (("warm",0,128),("steady",128,640),("drain",640,768),("measured",128,768)):
            scan=rows[l:h]
            tables["cadence"].append(f.gaps(j,name,scan))
            for part,sample in (("all",scan),("due",scan[::8]),("quiet",[r for i,r in enumerate(scan) if i%8])):
                row=f.timing(j,name,part,sample)
                row.update(mean_cycles=mean(r["cycles"] for r in sample),
                           topology_us=mean(r["topology"] for r in sample)/1000,
                           **{k:sum(r[k] for r in sample) for k in ("copper","probes","groups","payload",
                                                                  "taken","sent","stateCalls")})
                tables["timing"].append(row)
        for k in range(6):
            tables["capacity"].append(f.capacity(j,str(k),rows[k*128:(k+1)*128]))
    lookup={(r["job"],r["part"]):r for r in tables["timing"] if r["scene"]=="steady"}
    for i in range(3):
        for a,b in (("64-S","512-S"),("512-S","1024-S"),("1024-S","1024-P"),("1024-P","1024-O")):
            first,last=[x[:-1]+str(i)+x[-1] for x in (a,b)]
            for part in ("all","due","quiet"):
                x,y=lookup[first,part],lookup[last,part]
                if a.startswith("1024"):
                    check(all(x[k]==y[k] for k in ("taken","sent","checks","probes","stateCalls","payload")),
                          "different paired production")
                tables["pairs"].append(dict(first=first,last=last,part=part,ratio=y["mean_us"]/x["mean_us"],
                    **{key:y[key]-x[key] for key in ("mean_us","p50_us","p95_us","p99_us","host_us",
                                                      "engine_us","topology_us","alloc_B","mean_cycles")}))
    write(tables,out)


if __name__=="__main__":
    cli(report)
