"""A local viewer of two clocks and one numbered action. No cross-clock subtraction."""
import argparse
import json
from pathlib import Path
from revision290_report import rows,check

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"docs/first-use.html"


def integer(value):return int(value) if value else None


def render(data):
    def read(k):return rows(data/(k+".csv"))
    orders={(e["job"],e["visit"]):e for e in read("order")}
    answers={(e["job"],e["visit"]):e for e in read("action")}
    evidence={}
    for a in read("first"):
        x,cycle=int(a["x"]),int(a["cycle"])
        visit=str(x//32+8*(cycle-1))
        key=a["job"],visit
        click=answers[key]
        send=orders.get(key)
        check((a["status"]=="missing")==bool(send is None),"missing")
        r=dict(state=a["status"],visit=int(visit),tick=int(a["tick"]),extra=int(a["extra"]))
        for k in ("available","send","applied","stand","entry","needed","use","service_gap"):
            r[k]=integer(click["packet"] if k=="entry" else a[k])
        if send:
            for k in ("seq","current","required","collision","client_delta","post_delta","main_delta",
                      "use_wait","ack_wait"):r[k]=integer(send[k])
        evidence.setdefault(a["job"][0],{})[visit]=r
    check(len(evidence)==10 and all(len(g)==14 for g in evidence.values()),"coverage")
    base=Path(__file__).with_suffix(".html.in").read_text(encoding="utf8")
    return base.replace("__DATA__",json.dumps(evidence,separators=(",",":")))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    doc=render(ROOT/"experiments/307").encode()
    if a.check:check(DEST.read_bytes()==doc,"old chart")
    else:DEST.write_bytes(doc)
    print(DEST.name,len(doc))
