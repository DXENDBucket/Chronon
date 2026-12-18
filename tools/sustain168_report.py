"""Compare phase-aligned refills including both natural saves and the entire final region."""
import json
from statistics import median

import sustain168_runs as d
import deep159_report as deep
from mutate166_report import charges,tables,write,cli,check,prev


def report(root,out):
    pairs=[]
    def detail(data,j,c,rows,seq,enc,pauses):
        deep.detail(data,j,c,rows,seq,enc,pauses)
        charges(data,j,c,rows,seq)
        pairs.append(seq)
    data=tables(root,d,detail,False)
    path=root/"final"
    meta=json.loads((root/"runs/manifest.json").read_text())
    slots=deep.depth.previous.d.SLOTS
    check(set(meta["final"])=={f"{j}-{i}.bin" for j in d.JOBS for i in slots} and
          d.lab.manifest(path)==meta["final"],"final inputs")
    for job in d.JOBS:
        for i in slots:
            data["final"].append(dict(job=job,**deep.depth.previous.disk((path/f"{job}-{i}.bin").read_bytes(),i)))
    c,p=pairs
    check(len(c)==len(p)==12160 and all(all(x[k]==y[k] for k in ("step","made","order","added"))
          for x,y in zip(c,p)),"paired steps")
    for name,due in (("last",lambda k:k%512==504),("supply",lambda k:k%512==0),
                     ("ordinary_delivery",lambda k:k%512 not in (0,504))):
        a=[(x,y) for x,y in zip(c,p) if x["made"] and due(x["step"])]
        clean=[pair for pair in a if not any(r[k] for r in pair for k in ("possible","saves","encodes"))]
        for subset,sample in (("all",a),("matched",clean)):
            for i,arm in enumerate("CP"):
                group=[pair[i] for pair in sample]
                data["compared"].append(dict(arm=arm,kind=name,subset=subset,**prev.stats(group),
                    wins=sum(pair[i]["wall_ns"]<pair[1-i]["wall_ns"] for pair in sample),
                    **{k[:-3]+'_median_ms':round(median(t[k] for t in group)/1e6,6) for k in
                       ("input_ns","check_ns","dispatch_ns","blocks_ns","wall_ns")}))
    write(data,out)


if __name__=="__main__":
    cli(report)
