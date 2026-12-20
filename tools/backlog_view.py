"""Portable, deterministic phase summaries of the recorded #287 queues."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
from beyond_interference import ROOT,rows,check
from empty287_report import PAIRS

DEST=ROOT/"docs/backlog.html"
TEMPLATE=ROOT/"tools/backlog_view.html.in"


def dataset():
    turns=defaultdict(list)
    for v in rows(287,"interval"):turns[v["job"],int(v["phase"])].append(v)
    tours={(v["job"],int(v["phase"])):v for v in rows(287,"tour")}
    acts=rows(287,"contact")
    data={}
    for v in rows(287,"trial"):
        j=v["job"]
        steps=[]
        for w in range(12):
            by=turns[j,w]
            check(len(by)==128,"step count")
            total=lambda k:sum(int(t[k]) for t in by)
            keys="checked held issued refused expired removed saved unload cut offered".split()
            x={k:total(k) for k in keys}
            x.update(open=int(by[-1]["open"]),pending=int(by[-1]["pending"]),
                     gb=round(total("alloc")/1e9,3),blocked=sum(int(t["refused"])>0 for t in by))
            if w<6:
                x.update(ms=round(total("work")/128e6,3),msUnload=round(total("unload_ns")/128e6,3),
                         sim=total("sim"),sent=total("sent"))
            if (j,w) in tours:
                x["tour"]={k:int(v) for k,v in tours[j,w].items() if k!="job"}
            steps.append(x)
        a=[r for r in acts if r["job"]==j]
        check(len(a)==7 and sum(s["unload"] for s in steps[:6])==int(v["unloads"]),"world")
        data[j]=dict(steps=steps,mean=round(float(v["mean_us"])/1000,2),p99=round(float(v["p99_us"])/1000,2),
                     built=sum(int(r["saved"]) for r in a),early=sum(0<=int(r["effect"])<=250000000 for r in a),
                     late=round(int(v["tail_B"])/1e9,2))
    check(set(data)=={j for pair in PAIRS for j in pair},"worlds")
    return dict(data=data,pairs=PAIRS)


def render():
    body=json.dumps(dataset(),ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    return TEMPLATE.read_text(encoding="utf8").replace("__DATA__",body)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    doc=render()
    if p.parse_args().check:check(DEST.read_bytes()==doc.encode(),"refresh backlog.html")
    else:DEST.write_text(doc,encoding="utf8",newline="\n")
    print(DEST.name,len(doc),"characters")
