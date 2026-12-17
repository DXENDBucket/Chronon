"""Account for each group admission, the changed trigger phases and total work."""
import json
import load114_runs as d
from reach112_report import read,write,cli,check,tables


def report(root,out):
    meta,data=read(root,d)
    earlier=json.loads((d.drift.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]==earlier["jars"]["S"]!=meta["jars"]["C"],"reference")
    result=tables(meta,data,d)
    index={r["job"]:r for r in result["stages"]}
    pairs=[]
    for j,r in index.items():
        if j.endswith("C"):
            p=index[j[:-1]+"P"]
            pairs.append(dict(job=j,mode=r["mode"],
                net_us=round(p["mean_us"]+p["setup_us"]-r["mean_us"]-r["setup_us"],3),
                **{k:round(p[k]-r[k],3) for k in ("mean_us","p99_us","cpu_us","over50","alloc_B","span_us")}))
    write(dict(**result,pairs=pairs),out)


if __name__=="__main__":
    cli(report)
