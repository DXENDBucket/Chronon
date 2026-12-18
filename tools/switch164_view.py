"""Render the paired 640-tick periods and full-run totals. No network or third-party code."""
import argparse
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def render():
    data={}
    for table in ("route","periods"):
        with (ROOT/f"experiments/164/{table}.csv").open(encoding="utf8") as f:
            for r in csv.DictReader(f):
                part=data.setdefault(r["job"],{"C":[],"P":[]})[r["arm"]]
                period=int(r.get("period",0))
                size=(640 if period else 12160)//(1 if r["job"]=="both" else 2)
                if period!=len(part) or int(r["ticks"])!=size: raise ValueError("period")
                part.append([float(r[k])/scale for k,scale in (("mean_us",1000),("p99_us",1000),
                    ("over50",1),("encodes",1),("encode_ms",size),("outside_us",1000),
                    ("alloc_B",1e6),("cpu_us",1000),("save_ms",1))])
    if set(data)!={"both","0A164C","0A164P"} or any(len(a)!=20 for pair in data.values() for a in pair.values()):
        raise ValueError("groups")
    here=Path(__file__)
    html=here.with_suffix(".html").read_text(encoding="utf8")
    shared=here.with_name("serialization_view.html").read_text(encoding="utf8")
    css=shared.split("<style>")[1].split("</style>")[0]
    if html.count("@DATA@")!=1 or html.count("@CSS@")!=1: raise ValueError("template")
    return html.replace("@CSS@",css).replace("@DATA@",json.dumps(data,separators=(",",":"),sort_keys=True)).encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.parse_args().output.write_bytes(render())
