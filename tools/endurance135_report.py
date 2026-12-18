"""All inventory slots after shutdown. Check the transitions through two natural saves separately."""
import json
from collections import Counter

import cargo133_report as cargo
import endurance135_runs as d
from cargo133_report import prior,history,check,write,cli,lab
from line48_report import integer,inventory
from refill116_report import saved
from depth122_report import layers,budgets,encoding_frontier
from cancel110_report import features,classify


def disk(raw,index):
    root=d.nbt.compound(d.nbt.decode(raw))
    block=index%32,index//32
    check((integer(root,b"xPos"),integer(root,b"zPos"))==block,"chunk coordinates")
    kind,(sub,entries)=root[b"block_entities"]
    check((kind,sub,len(entries))==(9,10,15360),"fixture shape")
    seen=set()
    product=0
    cool=Counter()
    want={i:("minecraft:stone",64) for i in range(24)}
    for e in entries:
        x,y,z=[integer(e,k) for k in (b"x",b"y",b"z")]
        pos=x,y,z
        layer,part=divmod(y-4,5)
        check((x//16,z//16)==block and x%2==z%2==0 and 0<=layer<60 and 0<=part<4 and
              pos not in seen,"layout")
        seen.add(pos)
        _,name,_=saved.CELLS[part]
        check(e[b"id"]==(8,name.encode()),"block type")
        contents=inventory(e)
        check(contents==(want if part==0 else {}),"end inventory")
        product+=sum(n for _,n in contents.values())
        if part==1:
            check(integer(e,b"Work")==0,"residual work")
        if part==2:
            cool[integer(e,b"TransferCooldown")]+=1
    check(product==3840*24*64,"product")
    check(cool=={0:3840},"final cooldown")
    return dict(chunk=index,stations=3840,product=product,slots=3840*24,cooldown=str(sorted(cool.items())))


def report(root,out):
    result=cargo.tables(root,d)
    path=root/"final"
    m=json.loads((root/"runs/manifest.json").read_text())
    check(set(m["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in d.SLOTS} and
          lab.manifest(path)==m["final"],"final records")
    records=[]
    parts=[]
    strata=[]
    frontier=[]
    budget=[]
    for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
        history.overlay(rows,enc,list(history.clocks(clock,gc)))
        check(sum(r["saves"] for r in rows)==2,"natural saves")
        intervals=sorted((e["begin_ns"],e["end_ns"]) for e in enc if e["inside"])
        check(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),"overlapping encodes")
        formal=rows[121:12281]
        budget.extend(dict(job=j,**item) for item in budgets(formal))
        for name,part in (("all",formal),("delivery",[r for r in formal if r["made"]]),
                          ("ordinary",[r for r in formal if not r["made"]])):
            frontier.extend(dict(job=j,subset=name,**item) for item in encoding_frontier(part))
        parts.extend(dict(job=j,**r) for r in layers(rows,True))
        strata.extend(dict(job=j,**r) for r in classify(list(features(rows)))["summary"])
        for i in d.SLOTS:
            records.append(dict(job=j,**disk((path/f"{j}-{i}.bin").read_bytes(),i)))
    write(dict(**result,final=records,layers=parts,strata=strata,frontier=frontier,budgets=budget),out)


if __name__=="__main__":
    cli(report)
