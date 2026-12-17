"""Check the two expansion policies against identical per-tick witnesses and the 126 binary."""
import json

import restore130_runs as d
from reach112_report import read,write,cli,check,tables
from off92_report import LO,HI,prev

WITNESS=("tick","phase","made","attempts","order","reused","added","bulk","turns","dirty",
         "hits","fast","skipped","pipe","raw","empty","store","pending")


def same(a,b):
    check(len(a)==len(b)==528,"truncated pair")
    for i,(p,c) in enumerate(zip(a,b)):
        check(all(p[k]==c[k] for k in WITNESS),"pair diverged at step "+str(i))


def report(root,out):
    meta,data=read(root,d)
    earlier=json.loads((d.clock.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["C"]==earlier["jars"]["C"]!=meta["jars"]["P"],"unchanged local expansion")
    result=tables(meta,data,d)
    parts=[]
    pairs=[]
    joined={}
    for j,(rows,_) in data.items():
        if j.endswith("C"):
            same(data[j[:-1]+"P"][0],rows)
        for name,due in (("delivery",True),("quiet",False)):
            seq=[r for r in rows[LO:HI] if bool(r["made"])==due]
            check(len(seq)==(45 if due else 315),"cadence")
            parts.append(dict(job=j,variant=d.variant(j),part=name,**prev.stats(seq)))
            joined.setdefault((d.variant(j),name),[]).extend(seq)
    by={(item["job"],item["part"]):item for item in parts}
    for (j,name),c in by.items():
        if j.endswith("C"):
            p=by[j[:-1]+"P",name]
            pairs.append(dict(job=j,part=name,**{k:round(p[k]-c[k],3) for k in
                ("mean_us","p50_us","p95_us","p99_us","blocks_us","other_us","cpu_us","alloc_B","over50")}))
    pooled=[dict(variant=v,part=k,**prev.stats(seq)) for (v,k),seq in joined.items()]
    write(dict(**result,parts=parts,pairs=pairs,pooled=pooled),out)


if __name__=="__main__":
    cli(report)
