"""Equal work, aligned and offset: include the delivery-time materialization penalty."""
import json
from statistics import mean

import clock126_runs as d
from reach112_report import read,write,cli,check,tables
from off92_report import LO,HI,prev


def report(root,out):
    meta,data=read(root,d)
    earlier=json.loads((d.prior.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]==earlier["jars"]["C"]!=meta["jars"]["C"],"unchanged reference")
    result=tables(meta,data,d)
    index={r["job"]:r for r in result["stages"]}
    pairs=[]
    parts=[]
    for j,c in index.items():
        rows=data[j][0][LO:HI]
        for label,keep in (("quiet",lambda r:r["made"]==0),("delivery",lambda r:r["made"]>0)):
            seq=[r for r in rows if keep(r)]
            if seq:
                parts.append(dict(job=j,mode=c["mode"],kind=label,**prev.stats(seq),
                                  block_us=mean(r["blocks_ns"] for r in seq)/1000))
        if j.endswith("C"):
            p=index[j[:-1]+"P"]
            pairs.append(dict(job=j,mode=c["mode"],
                net_us=round(p["mean_us"]+p["setup_us"]-c["mean_us"]-c["setup_us"],3),
                **{k:round(p[k]-c[k],3) for k in ("mean_us","p99_us","cpu_us","over50","alloc_B","span_us")}))
    write(dict(**result,pairs=pairs,parts=parts),out)


if __name__=="__main__":
    cli(report)
