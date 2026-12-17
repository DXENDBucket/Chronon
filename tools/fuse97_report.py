"""Keep all dirty operations visible and price the branch in real server ticks."""
import fuse97_runs as d
from off92_report import read,analyze,write,cli,check,LO,HI
import json


def report(root,out):
    meta,data=read(root,d)
    previous=json.loads((d.prev.EXP/"runs/manifest.json").read_text())
    check(meta["jars"]["P"]==previous["jars"]["C"]!=meta["jars"]["C"],"control")
    tables=analyze(meta,data,enabled="PC")
    details=[]
    for j,(rows,_) in data.items():
        if not j.endswith("C"):
            continue
        for due in (0,1):
            sample=[r for r in rows[LO:HI] if bool(r["made"])==due]
            details.append(dict(job=j,due=due,ticks=len(sample),
                    **{k:sum(t[k] for t in sample) for k in ("dirty","writes","skipped","pipe","raw","store")}))
    write(dict(**tables,marks=details),out)


if __name__=="__main__":
    cli(report)
