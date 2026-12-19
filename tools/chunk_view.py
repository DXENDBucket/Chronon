"""Offline scene explorer. Geometry is a prediction, charts are actual complete server intervals."""
import json
from pathlib import Path
from statistics import mean
import cover219_report as report

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/chunks.html"
LABELS={"N":"一人","M":"同区块","H":"相隔 6 块","F":"相隔 32 块","T":"连续移位"}
# Distances in this page always refer to chunks, never blocks.
WINDOW=16


def data(folder):
    result={}
    for scene in LABELS:
        seq=[]
        for i in range(3 if scene in "NMF" else 1):
            j=str(i)+scene
            _,loop,_,_,cover=report.one(folder,j)
            intervals=[]
            for k in range(0,len(loop),WINDOW):
                span=loop[k:k+WINDOW]
                cells=cover[k:k+WINDOW]
                micro=[(t["span"]-t["idle"]-t["yield_ns"])/1000 for t in span]
                x=report.d.SECOND.get(scene)
                if scene=="T": x=([x]+list(report.d.MOVES))[k//128]
                row=[x,round(mean(micro)),round(max(micro)),*[
                     round(mean(c[key] for c in cells),1) for key in ("holders","ticking","simulated","saveChecks")],
                     sum(c["sent"] for c in cells),sum(c["unloading"] for c in cells)]
                intervals.append(row)
            seq.append(intervals)
        result[scene]=seq
    return result


def render(folder=ROOT/"experiments/219/runs"):
    page=Path(__file__).with_name("chunks.in.html").read_text(encoding="utf8")
    return page.replace("__SERIES__",json.dumps(data(folder),separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
