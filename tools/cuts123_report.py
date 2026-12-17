"""Measure actual chunk cuts and check full typed Anvil records against each in-memory trace."""
import csv
import gzip
import hashlib
import math
from statistics import mean

import cuts123_runs as d
from cuts123_runs import check, lab
from cross61_report import cli, old, write
from line48_report import inventory, integer, nbt
from persist85_report import CELLS


def uint(n,size=4):
    return n.to_bytes(size,"big")


def named(name,kind,v):
    return uint(kind,1)+uint(len(name),2)+name+payload(kind,v)


def payload(kind,v):
    if kind==10:
        return b"".join(named(name,*field) for name,field in v.items())+b"\0"
    if kind==9:
        t,items=v
        return uint(t,1)+uint(len(items))+b"".join(payload(t,item) for item in items)
    if kind==8:
        return uint(len(v),2)+v
    if kind in (7,11,12):
        return uint(len(v)//{7:1,11:4,12:8}[kind])+v
    return v


def disk(raw,x,k,prev):
    root=nbt.compound(raw)
    check(named(b"",10,root)==raw,"lossless NBT")
    check((integer(root,b"xPos"),integer(root,b"zPos"))==(x,0),"chunk")
    typ,(kind,entities)=root[b"block_entities"]
    check((typ,kind,len(entities))==(9,10,256),"entity count")
    current={}
    bodies=set()
    stacks=set()
    size=items=same=unchanged=0
    for tag in entities:
        p,y,q=(integer(tag,a) for a in (b"x",b"y",b"z"))
        pos=p,y,q
        check(p//16==x and q//16==0 and p%2==q%2==0 and 4<=y<=7 and pos not in current,"coordinates")
        key,block,item=CELLS[y-4]
        check(tag[b"id"]==(8,block.encode()),"identity")
        cells=inventory(tag)
        full=23 if y==4 and x==2 else 0
        count={4:k//8-1,5:1,6:1,7:5-k//8}[y]
        expected={slot:(item,64) for slot in range(full)}
        if count:
            expected[full]=(item,count)
        check(cells==expected,"slot or stack")
        if y==5:
            check(integer(tag,b"Work")==k%8,"work")
        if y==6:
            check(integer(tag,b"TransferCooldown")==8-k%8,"cooldown")
        encoded=payload(10,tag)
        inv={integer(i,b"Slot",1):payload(10,i) for i in tag[b"Items"][1][1]}
        size+=len(encoded)
        bodies.add(payload(10,{key:v for key,v in tag.items() if key not in (b"x",b"y",b"z")}))
        oldbody,oldinv=prev.get(pos,(None,{}))
        current[pos]=encoded,inv
        if encoded==oldbody:
            same+=len(encoded)
        for slot,data in inv.items():
            items+=len(data)
            stacks.add(data)
            if oldinv.get(slot)==data:
                unchanged+=len(data)
    stats=dict(raw_B=len(raw),entities_B=size,items_B=items,other_B=len(raw)-size,
               bodies=len(bodies),stack_values=len(stacks),unique_items_B=sum(map(len,stacks)),
               same_entities_B=same,same_items_B=unchanged)
    return current,stats


def rows(path):
    with gzip.open(path,"rt",encoding="ascii") as f:
        return [{k:(v if k=="sha256" else int(v)) for k,v in r.items()} for r in csv.DictReader(f)]


def dist(vals):
    n=len(vals)
    s=sorted(vals)
    return dict(n=n,mean_us=mean(s)/1000,**{"p%d_us"%p:s[math.ceil(p*n/100)-1]/1000 for p in (50,95,99)},
                over50=sum(t>50_000_000 for t in s))


def detail(path,j):
    ticks=rows(path/f"{j}-time.csv.gz")
    check([r["step"] for r in ticks]==list(d.STEPS),"step")
    cut={}
    for r in rows(path/f"{j}-cuts.csv.gz"):
        k,x,z=r["step"],r["x"],r["z"]
        check(0<=x<4 and 0<=z<4 and k in d.STEPS and (k,x,z) not in cut,"unique cut")
        check(r["ns"]>0 and r["cpu_ns"]>=0 and r["alloc_B"]>0,"clocks")
        if j.endswith("D"):
            check(r["blocks"]==256 and r["items"]==64*(3+23*(x>=2)+(16<=k<40)) and
                  r["ns"]>=r["block_ns"]>=r["item_ns"]>0 and
                  min(r[t] for t in ("copy_ns","check_ns","extra_B"))>0,"nested clocks or counters")
        else:
            check(not any(r[t] for t in ("blocks","items","block_ns","item_ns","copy_ns","check_ns","extra_B")),
                  "unexpected trace")
        cut[k,x,z]=r
    check(len(cut)==16*len(d.STEPS),"missing cut")
    for r in ticks:
        check(r["tick_ns"]>=r["flush_ns"]>=sum(cut[r["step"],x,z]["ns"] for x in range(4) for z in range(4))
              and r["cpu_ns"]>=0 and min(r["heap_B"],r["alloc_B"])>0,"save clock")
    return ticks,cut


def records(path,j,cut):
    prev={0:{},2:{}}
    with (path/f"{j}.anvil").open("rb") as f:
        for k in d.STEPS:
            for x in (0,2):
                prefix=nbt.take(f,4)
                record=prefix+nbt.take(f,int.from_bytes(prefix,"big"))
                raw=nbt.decode(record)
                expected=hashlib.sha256(raw).hexdigest() if j.endswith("D") else "-"
                check(cut[k,x,0]["sha256"]==expected,"trace differs from flushed bytes")
                prev[x],result=disk(raw,x,k,prev[x])
                yield dict(job=j,step=k,depth=23 if x else 0,anvil_B=len(record),**result)
        check(not f.read(1),"trailing sample")


def analyze(path,jobs):
    timing,parts,stats=[],[],[]
    for j in jobs:
        d.validate(d.h.host.records(path/f"{j}.csv.gz"),j)
        ticks,cut=detail(path,j)
        stats.extend(records(path,j,cut))
        formal=[r for r in ticks if r["step"]>=17]
        timing.append(dict(job=j,**dist([r["tick_ns"] for r in formal]),
                           flush_us=mean(r["flush_ns"] for r in formal)/1000,
                           cpu_us=mean(r["cpu_ns"] for r in formal)/1000,
                           alloc_B=mean(r["alloc_B"] for r in formal),heap_peak_B=max(r["heap_B"] for r in formal)))
        for deep in (0,23):
            seq=[v for (k,x,z),v in cut.items() if k>=17 and (x>=2)==bool(deep)]
            def avg(field):
                return mean(v[field] for v in seq)
            parts.append(dict(job=j,depth=deep,**dist([r["ns"] for r in seq]),
                              block_us=avg("block_ns")/1000,item_us=avg("item_ns")/1000,
                              copy_us=avg("copy_ns")/1000,check_us=avg("check_ns")/1000,
                              alloc_B=avg("alloc_B"),extra_B=avg("extra_B")))
    sizes=[]
    for depth in (0,23):
        seq=[r for r in stats if r["step"]>=17 and r["depth"]==depth]
        sizes.append(dict(depth=depth,n=len(seq),**{k:mean(r[k] for r in seq)
                           for k in list(seq[0])[3:]}))
    return dict(timing=timing,parts=parts,sizes=sizes,records=stats)


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+s for j in d.JOBS for s in (".csv.gz","-time.csv.gz","-cuts.csv.gz",".anvil")])
    check(meta["sources"]==d.sources() and meta["jobs"]==d.JOBS and meta["flags"]==lab.FLAGS and
          meta["properties"]==lab.PROPS and meta["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS}
          and meta["generated"]==hashlib.sha256(d.bench().encode()).hexdigest(),"driver drift")
    write(analyze(path,d.JOBS),out)


if __name__=="__main__":
    cli(report)
