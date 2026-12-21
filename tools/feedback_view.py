"""Self-contained, tick-aligned feedback viewer; regular opportunities only."""
import json
import argparse
from beyond_dispatch import ROOT,rows

DEST=ROOT/"docs/feedback.html"


def render():
    payload={}
    for n,name in ((309,"prior"),(310,"progress"),(311,"pairedSignal")):
        for r in rows(n,name):
            if int(r["extra"]):continue
            label=str(307 if n==309 else n)+" · "+r["job"]
            values=["low","high","batch","position","combined"] if n==309 else ["low","high","unacked","valid","best","raw"]
            if n==311:values+=["marker"]
            samples=payload.setdefault(label,[])
            if len(samples)+129!=int(r["step"]):raise ValueError("missing regular service")
            samples.append([int(r[k]) for k in values])
    if len(payload)!=24 or any(len(g)!=640 for g in payload.values()):raise ValueError("incomplete streams")
    raw=json.dumps(payload,separators=(",",":"),ensure_ascii=False)
    return (
        (ROOT/"tools/feedback_view.html.in").read_text("utf8").replace("__STREAMS__",raw)).encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    a=parser.parse_args()
    page=render()
    if a.check:
        if page!=DEST.read_bytes():raise ValueError("stale viewer")
    else:DEST.write_bytes(page)
    print(DEST.name,len(page))
