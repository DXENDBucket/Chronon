"""Independent progress information bounds and paired kernel timings."""
import csv
import gzip
import itertools
import math
import re
from statistics import mean

import planes129_runs as d
from planes129_runs import check
from cross61_report import old,cli,write
from cuts123_report import dist


def reach(target):
    # Identical inventories, identical full outputs. Restore common off before observation.
    values=[0]*len(target)
    for k in range(8):
        for i,enabled in enumerate(t>k for t in target):
            if enabled:
                values[i]=min(8,values[i]+1)
    return tuple(values)


def emit(values):
    # One input each. No reads or selective interventions after the cut. Unblock every output.
    result=[0]*8
    for value in values:
        for k in range(8):
            value=min(8,value+1)
            if value==8:
                result[k]+=1
                break
    return tuple(result)


def bounds(n):
    all_states=9**n
    output_states=math.comb(n+7,7)
    count=distinct=0
    if n<=5:
        seen=set()
        for target in itertools.product(range(9),repeat=n):
            v=reach(target)
            check(v==target,"reachability")
            seen.add(emit(v))
            count+=1
        distinct=len(seen)
        check(count==all_states and distinct==output_states,"quotient")
    return dict(n=n,readable_bits=(all_states-1).bit_length(),count_only_bits=(output_states-1).bit_length(),
                shared_only_bits=4,planes_bits=n*4,byte_array_bits=n*8,
                enumerated=count,distinct_outputs=distinct)


def audit(path,i):
    text=(path/f"{i}.txt").read_text(encoding="utf8")
    # Eager publication also leaks lane 63's transition from 0 to 1 to lane 0.
    check(re.fullmatch(r"early=false B0/8/6/0;F0/0/6;\nearly=true B0/8/7/1;F0/0/7;\n"
                       r"ticks=16384 reads=3145728 events=42676 checkpoints=1280\n",text),"guard")
    with gzip.open(path/f"{i}.csv.gz","rt") as f:
        rows=list(csv.DictReader(f))
    check(len(rows)==8192,"length")
    for j in range(4):
        name=d.SCENES[(i+j)%4]
        order="CP" if (i+j//2)&1 else "PC"
        signature=None
        for k,arm in enumerate(order):
            start=1024*(2*j+k)
            part=rows[start:start+1024]
            check(all((r["scene"],r["arm"],int(r["tick"]))==(name,arm,t) and int(r["ns"])>0
                      for t,r in enumerate(part)),"paired run")
            fields=("cpu_ns","allocated","heap","events","state","output")
            check(len({tuple(r[key] for key in fields) for r in part})==1,"run totals")
            row=part[0]
            after=tuple(int(row[key]) for key in fields[3:])
            if signature is not None:
                check(signature==after,"order or state mismatch")
            signature=after
            check(after[-1]==(0 if name=="closed" else 61440*128),"output")
            yield dict(run=i,scene=name,order=order,arm=arm,**dist([int(r["ns"]) for r in part]),
                       cpu_us=int(row["cpu_ns"])/1024000,alloc_B=int(row["allocated"])/1024,
                       heap_B=int(row["heap"]),deliveries=after[-1])


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,[f"{i}.{suffix}" for i in d.JOBS for suffix in ("csv.gz","txt")])
    check(m["flags"]==d.FLAGS and m["runs"]==len(d.JOBS) and m["sources"]==d.sources(),"manifest")
    stages=[item for i in d.JOBS for item in audit(path,i)]
    summary=[]
    for name in d.SCENES:
        by={(r["run"],r["arm"]):r for r in stages if r["scene"]==name}
        delta=[by[i,"P"]["mean_us"]-by[i,"C"]["mean_us"] for i in d.JOBS]
        check(sum(by[i,"P"]["order"]=="CP" for i in d.JOBS)==2,"order balance")
        summary.append(dict(scene=name,reference_us=mean(by[i,"P"]["mean_us"] for i in d.JOBS),
            planes_us=mean(by[i,"C"]["mean_us"] for i in d.JOBS),wins=sum(v>0 for v in delta),
            min_saved_us=min(delta),max_saved_us=max(delta)))
    write(dict(stages=stages,summary=summary,bounds=[bounds(i) for i in (*range(1,6),8,64,512,61440)]),out)


if __name__=="__main__":
    cli(report)
