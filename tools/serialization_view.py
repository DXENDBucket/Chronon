"""Build the offline per-depth explorer from audited per-cut totals."""
import argparse
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def data():
    periods={}
    with (ROOT/"experiments/159/layers.csv").open(encoding="utf8") as table:
        for r in csv.DictReader(table):
            arm=r["job"][-1]
            rows=periods.setdefault(arm,[])
            if int(r["full"])!=len(rows) or int(r["deliveries"])!=64:
                raise ValueError("depth")
            rows.append({name:float(r[name]) for name in
                ("full","encodes","allocated","encode_ms","physical_slots","published_slots","list_B","slow")})
    if set(periods)!={"C","P"} or any(len(rows)!=24 for rows in periods.values()):
        raise ValueError("series")
    return periods


def render():
    template=Path(__file__).with_name("serialization_view.html").read_text(encoding="utf8")
    if template.count("@DEPTH@")!=1: raise ValueError("template")
    return template.replace("@DEPTH@",json.dumps(data(),separators=(",",":"),sort_keys=True)).encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.parse_args().output.write_bytes(render())
