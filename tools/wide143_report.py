"""Verify the expanded rectangle, inventory model and every synchronous production cycle."""
from collections import Counter
from unittest.mock import patch

import wide143_runs as d
from ceiling137_report import prior,history,cargo,check,write,cli,debt,pressure,BUDGET
from off92_report import prev


def keys(k,supplied,per_chunk):
    # A pull runs at 0, the first move into a press at 8, the first stone at 16.
    stock=supplied-min(128,1+k//8)
    made=max(0,k//8-1)
    check(0<=stock<=64 and 0<=made<=128,"inventory phase")
    raw=(stock,int(0<=k<1024),int(8<=k<1032))
    stone=[64]*(made//64)+[made%64]
    entries=[(item,n) for item,group in enumerate((raw,stone)) for n in group if n]
    return per_chunk*len(entries),len(set(entries))


def inventory(row):
    k=row["step"]
    supplied=128 if k>=512 else 64
    count=row["encodes"]
    # Encoding can occur on either side of the block-entity interval, never mid-line.
    before,after=[keys(step,supplied,row["size"]//d.CHUNKS) for step in (k-1,k)]
    possibilities={(a*before[0]+(count-a)*after[0],a*before[1]+(count-a)*after[1]) for a in range(count+1)}
    check((row["learned"]+row["repeated"],row["learned"]) in possibilities,"encoded stacks "+str(k))


def overlay(rows,encodes,pauses):
    check(rows and pauses,"support")
    calls=Counter()
    duration=Counter()
    issued=Counter()
    chunks=Counter()
    previous=0
    for e in encodes:
        k=e["step"]
        a,b=e["begin_ns"],e["end_ns"]
        check(0<=k<len(rows) and 0<=e["x"]<d.CX and 0<=e["z"]<d.CZ and
              previous<=a<b and e["inside"] in (0,1),"encode")
        previous=b
        r=rows[k]
        if e["inside"]:
            check(r["begin_ns"]<=a<b<=r["begin_ns"]+r["wall_ns"],"inside")
            calls[k]+=1
            duration[k]+=b-a
            chunks[e["x"],e["z"]]+=1
        else:
            lo=rows[k-1]["begin_ns"]+rows[k-1]["wall_ns"] if k else 0
            check(lo<=a<b<=r["begin_ns"],"outside")
        issued[k]+=1
    check(len(chunks)==d.CHUNKS,"incomplete encoding coverage")
    count=0
    for r in rows:
        k=r["step"]
        count+=issued[k]
        check(calls[k]==r["encodes"] and duration[k]==r["encode_ns"]<=r["wall_ns"] and
              r["target_issued"]==count,"charge")
        if calls[k]:
            inventory(r)
        a,b=r["begin_ns"],r["begin_ns"]+r["wall_ns"]
        r["possible"]=sum(p["end_hi"]>a and p["begin_lo"]<b for p in pauses)
        r["overlap"]=sum(p["end_lo"]>a and p["begin_hi"]<b for p in pauses)
        r["outstanding"]=r["issued"]-r["completed"]
    end=rows[-1]
    check(end["pending"]==end["outstanding"]==0 and end["target_done"]==len(encodes),"drained")


def capacity(job,config,rows):
    cargo.verify(rows,config,"C")
    sample=rows[121:1001]
    check(len(rows)==1033 and len(sample)==880,"window size")
    for i in range(0,len(sample),8):
        check(sum(r["made"] for r in sample[i:i+8])==config[0],"completed cycle")
    count=sum(r["made"] for r in sample)
    span=rows[1001]["begin_ns"]-rows[121]["begin_ns"]
    streak,lag=debt(sample)
    stop=rows[-1]
    return dict(job=job,n=config[0],chunks=d.CHUNKS,layers=config[0]//d.PLANE,ticks=len(sample),
        completed=count,span_ms=round(span/1e6,3),per_sec=round(count*1e9/span,1),
        max_consecutive_overloaded_20=streak,formal_lag_ms=lag/1e6,
        rolling_overloaded_20=sum(sum(r["wall_ns"] for r in sample[i:i+20])>20*BUDGET
                                  for i in range(len(sample)-19)),
        pressure=max(max(r["qin"],r["qout"]) for r in sample),refill_us=rows[512]["wall_ns"]/1000,
        issued=stop["issued"],done=stop["completed"],pending=stop["pending"],
        target_issued=stop["target_issued"],target_done=stop["target_done"],
        target_peak=max(r["target_issued"]-r["target_done"] for r in rows),
        slow_encoding=sum(r["wall_ns"]>BUDGET and r["encodes"]>0 for r in sample),
        slow_delivery=sum(r["wall_ns"]>BUDGET and r["made"]>0 for r in sample),
        **pressure(sample,rows[1001]))


def breakdown(job,rows):
    # The four groups are disjoint. Co-occurrence alone cannot assign the cost of a pause.
    for deliver in (0,1):
        for encode in (0,1):
            subset=[r for r in rows if bool(r["made"])==deliver and bool(r["encodes"])==encode]
            if subset:
                yield dict(job=job,delivery=deliver,encoding=encode,**prev.stats(subset),
                           encoding_ms=round(sum(r["encode_ns"] for r in subset)/1e6,3),
                           refill=sum(bool(r["added"]) for r in subset))


def report(root,out):
    with patch.object(d.batch,"annotate",d.annotate),patch.object(history,"overlay",overlay):
        result=prior.tables(root,d)
        limits=[]
        locations=[]
        groups=[]
        for j,c,rows,clock,enc,gc,setup in history.read(root,prior.driver(d)):
            limits.append(capacity(j,c,rows))
            groups.extend(breakdown(j,rows[121:1001]))
            for z in range(d.CZ):
                for x in range(d.CX):
                    records=[e for e in enc if (e["x"],e["z"])==(x,z)]
                    formal=[e for e in records if e["inside"] and 121<=e["step"]<=1000]
                    locations.append(dict(job=j,x=x,z=z,lines=c[0]//d.CHUNKS,records=len(records),
                        formal=len(formal),formal_ns=sum(e["end_ns"]-e["begin_ns"] for e in formal)))
    write(dict(**result,capacity=limits,chunks=locations,groups=groups),out)


if __name__=="__main__":
    cli(report)
