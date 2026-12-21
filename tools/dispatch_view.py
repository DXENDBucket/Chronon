"""Render the same command, observed by two servers. No live network or world access."""
import argparse
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"docs/dispatch.html"
TEMPLATE=Path(__file__).with_suffix(".html.in")


def load(root,stem):
    with (root/(stem+".csv")).open(encoding="ascii") as f:
        yield from csv.DictReader(f)


def pairs(root):
    actions={(r["job"],r["step"]):r for r in load(root,"action")}
    rows={}
    for v in load(root,"path"):
        j,t=v["job"],v["step"]
        a=actions.get((j,t),{})
        def ms(k):
            val=int(v[k])
            return round(val/1e6,3) if val>=0 else None
        times=[ms(k) for k in ("full","last","tracked","added","opportunity","send","apply","needed","sim","use")]
        if a:
            times[6]=round(int(a["apply"])/1e6,3)
            times[9]=round(int(a["use"])/1e6,3) if a["saved"]=="1" else None
        times.insert(8,round(int(a["packet"])/1e6,3) if a else None)
        row=dict(t=times,end=ms("exit"),reason=int(v["why"]),via=int(v["via"]),extra=int(v["extra"]),
                 state=v["action"],seen=int(v["timely"]),joint=int(v["joint"]))
        code=(int(j[0])//2,int(t))
        pair=rows.setdefault(code,dict(pair=code[0],step=int(t),x=int(v["x"])//32,
                              dwell=int(v["dwell"]),gap=int(v["gap"]),phase=int(v["phase"]),arms=[None,None]))
        arm=int(j[0])%2
        if pair["x"]*32!=int(v["x"]) or pair["arms"][arm]:raise ValueError("ambiguous pair")
        pair["arms"][arm]=row
    return [rows[k] for k in sorted(rows)]


def render(root):
    data=pairs(root)
    if len(data)!=1085 or not all(all(item["arms"]) for item in data):raise ValueError("incomplete history")
    inline=json.dumps(data,separators=(",",":")).replace("<",r"\u003c")
    return TEMPLATE.read_text(encoding="utf8").replace("__DATA__",inline)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    body=render(ROOT/"experiments/297").encode()
    if p.parse_args().check:
        if body!=DEST.read_bytes():raise ValueError("stale dispatch.html")
    else:DEST.write_bytes(body)
    print(DEST.name,len(body),"bytes")
