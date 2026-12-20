"""Reconstruct filters and every accounting event for a sparse bulk reserve and a cold withdrawal."""
from qa_pointer import sources_match
from collections import defaultdict
from functools import lru_cache
import json
from statistics import mean
import bin212_runs as d
import depot209_report as v
import grid206_report as grid
from grid206_report import read,write,check,cli,integer,inventory,f,n,MASK,signed


@lru_cache(None)
def fold(cold,w,grouped):
    h=0
    paid=min(w+1,80)
    shipped=min(max(w-2,0),80)
    for i in range(1024):
        fuel=i>=512
        line=i%512
        material=1+line%2
        if not cold:
            before=paid-shipped if fuel else min(w,80)-min(max(w-3,0),80)
            out=material if not fuel and 3<=w<83 else 0
            take=(3 if fuel else material) if w<80 else 0
            after=before-int(out!=0)+int(take!=0)
        else:
            before=after=take=0
            out=material if fuel and w<80 else 0
        if fuel:
            scale=4 if grouped else 1
            # All storing ports precede withdrawals. Earlier readers of a shared cell
            # have already received one item each in this very wave.
            if cold:
                before=max(0,(80-w)*scale-(line%16//4 if grouped else 0))
                after=before-int(out!=0)
            else:
                before+=shipped*scale
                after+=shipped*scale
        h=(h*1000003+31*(31*(31*i+line)+out)+take+1009*before+1013*after)&MASK
    return signed(h)


def audit(rows,key,players=0):
    cold=key[-1]=="Q"
    cells=128 if key[-2]=="G" else 512
    check(len(rows)==768 and rows[0]["time"]%8==0 and rows[0]["begin"]==0,"capture")
    end=0
    for i,r in enumerate(rows):
        check((r["step"],r["time"])==(i+1,rows[0]["time"]+i) and r["begin"]>=end and
              r["cycles"]>0 and r["players"]==players and r["wall"]==r["host"]+r["engine"] and
              0<=r["topology"]<=r["engine"] and min(r["alloc"],r["cpu"],r["queue"])>=0,"clock")
        end=r["begin"]+r["wall"]
        w=i//8
        due=int(i%8==0)
        paid=80 if cold else min(w+1,80)
        put=80 if cold else min(max(w-2,0),80)
        pick=min(w+1,80) if cold else 0
        check((r["stone"],r["slate"],r["coal"],r["bricks"],r["deep"])==
              (256*paid,256*paid,512*paid,256*put,256*put),"debit")
        check((r["put0"],r["put1"],r["pick0"],r["pick1"],r["cells"])==
              (256*put,256*put,256*pick,256*pick,cells*int(put>pick)),"stored")
        check(r["records"]==r["active"]==512*int(not cold and w<82),"in flight")
        check((r["checks"],r["hash"])==(1024*due,fold(cold,w,cells==128)*due),"order")
        check((r["groups"],r["copper"],r["probes"],r["stateCalls"])==
              (128*due,3712*due,18816*due,2304*due),"network")
        sent=512*int(w<80 if cold else 3<=w<83)
        check((r["taken"],r["sent"],r["blocked"],r["offline"],r["cancelled"])==
              (1024*due*int(not cold and w<80),sent*due,0,0,0),"transfer")
        dirty=w<(80 if cold else 83)
        check(r["payload"]==(64+24*1024+32*r["records"]+48+20*(1024+r["cells"]))*due*dirty,"encoded")


def disk(path,key,kind=None):
    layout=kind or key
    cold=layout[-1]=="Q"
    shared=layout[-2]=="G"
    paid,roads,pending,totals,rules,stock=v.ledger(path/(key+".dat"))
    check(paid==(20480,20480,40960,20480,20480) and not pending and
          totals==(20480,20480,20480*int(cold),20480*int(cold)),"totals")
    check(roads==tuple((i,*d.g.dock(1024,i),i%512,3) for i in range(1024)),"route")
    expected=[]
    bins=defaultdict(int)
    for i in range(1024):
        line=i%512
        owner=line-(line%16//4)*4
        slot=99999999 if shared else 99999999-30000000*(line%16//4)
        expected.append((i,owner,slot,512 if i<512 else 0,0 if cold or i<512 else 2-line%2))
        if i<512 and not cold: bins[owner,slot]+=80
    check(rules==tuple(expected),"filter")
    check(stock==tuple((bank,slot,512,0 if bank%2 else quantity,quantity if bank%2 else 0)
                       for (bank,slot),quantity in sorted(bins.items())),"balances")
    boxes=f.chunk(path/(key+".bin"))
    root=n.nbt.compound(n.nbt.decode((path/(key+"-south.bin")).read_bytes()))
    check((integer(root,b"xPos"),integer(root,b"zPos"))==(0,1),"adjacent")
    for e in root[b"block_entities"][1][1]:
        xyz=tuple(integer(e,k) for k in (b"x",b"y",b"z"))
        check(xyz not in boxes,"duplicate")
        boxes[xyz]=e
    for i in range(1024):
        x,y,z=d.g.dock(1024,i)
        item="minecraft:deepslate_bricks" if i%2 else "minecraft:stone_bricks"
        target={0:(item,64),1:(item,16)} if cold and i>=512 else {}
        def box(dx,dy,items,kind=b"minecraft:barrel"):
            cell=boxes[x+dx,y+dy,z]
            check(cell[b"id"]==(8,kind) and inventory(cell)==items,f"physical {i} {dx} {dy}")
        box(-1,0,{})
        drain=i%4<2
        box(1,0,{} if drain else target)
        if drain:
            box(1,-1,{},b"minecraft:hopper")
            box(1,-2,target)
        check(integer(boxes[x+2,y,z],b"OutputSignal")==int(bool(target) and not drain),"signal")
    return dict(job=key,paid=paid[2],routes=len(roads),cells=len(stock),native=sum(bins.values()),
                physical=totals[2]+totals[3],state_B=48+20*(len(stock)+len(rules)),
                file_B=(path/(key+".dat")).stat().st_size)


def measure(tables,j,rows):
    for k in range(6):
        tables["capacity"].append(f.capacity(j,str(k),rows[k*128:(k+1)*128]))
    for name,l,h in (("warm",0,128),("steady",128,640),("drain",640,768),("all",0,768)):
        scan=rows[l:h]
        tables["cadence"].append(f.gaps(j,name,scan))
        for part,sample in (("all",scan),("due",scan[::8]),("quiet",[r for i,r in enumerate(scan) if i%8])):
            row=f.timing(j,name,part,sample)
            row.update(cycles=mean(r["cycles"] for r in sample),
                       topology_us=mean(r["topology"] for r in sample)/1000,
                       **{k:sum(r[k] for r in sample) for k in ("probes","payload","taken","sent","stateCalls")})
            tables["timing"].append(row)


def report(root,out):
    path=root/"runs"
    keys=[j+k for j in d.JOBS for k in "IQ"]
    m=f.old.manifest(path,[j+k for j in keys for k in (*f.SUFFIX,"-south.bin")])
    demo=json.loads((d.q.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(m["jobs"]==d.JOBS and sources_match(m["sources"],d.sources()) and m["flags"]==d.lab.FLAGS and
          set(m["snapshot"])=={"S","G"} and all(m["server"].get(k)==v for k,v in demo["server"].items()
                                               if k!="chronon.jar"),"environment")
    tables=defaultdict(list)
    for j in keys:
        lines=(path/(j+".txt")).read_text().splitlines()
        check(lines[:8]==v.HEADER and "LIVE measured 768" in lines and
              any(t.startswith("Sprint completed") for t in lines) and
              lines[-1]=="All dimensions are saved","lifecycle")
        rows=read(path/(j+".csv.gz"))
        audit(rows,j)
        tables["stock"].append(disk(path,j))
        measure(tables,j,rows)
    write(tables,out)


if __name__=="__main__":
    cli(report)
