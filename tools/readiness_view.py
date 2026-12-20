"""Portable, local-only timeline of the 236 probes. Never issues game queries."""
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path


ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/readiness.html"
EXP=ROOT/"experiments/236"


def raw(j,name):
    with gzip.open(EXP/"runs"/f"{j}-{name}.csv.gz","rt",encoding="ascii") as stream:
        for v in csv.DictReader(stream):
            yield {k:int(x) for k,x in v.items()}


def payload():
    out={}
    tasks=defaultdict(dict)
    with (EXP/"claims.csv").open(encoding="ascii") as f:
        for v in csv.DictReader(f):
            if int(v["age"])>200:
                tasks[v["job"]][v["task"]]=[int(v[k]) for k in
                    ("task","cx","cz","acquisition","cancel","release")]
    for j in ("0RM","1RM","0HM"):
        loop=list(raw(j,"loop"))
        tries=list(raw(j,"retry234"))
        if len(loop)!=768 or len(tries)!=1152:raise ValueError("length")
        data=[]
        for i,v in enumerate(tries):
            if v["step"]!=i+1:raise ValueError("step")
            fields=[v["generation"]+v["sync"],v["distinct"],v["initial"],v["eligible"],v["removed"]]
            if i<768:
                t=loop[i]
                fields.extend([round((t["span"]-t["idle"]-t["yield_ns"])/1000),round(t["unload_ns"]/1000)])
            data.append(fields)
        out[j]=dict(rows=data,tasks=sorted(tasks[j].values()))
    return out


def render():
    template=Path(__file__).with_name("readiness.html.in").read_text(encoding="utf8")
    data=json.dumps(payload(),separators=(",",":"),allow_nan=False)
    return template.replace("__DATA__",data).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
