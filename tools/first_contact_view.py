"""Offline paired survival journeys. Use the raw ns for inclusive deadlines."""
import argparse
import json
from beyond_interference import ROOT,rows,check
from contact280_report import LIMITS,POINTS
from flight283_report import PAIRS

DEST=ROOT/"docs/first-contact.html"
LAYOUT=ROOT/"tools/first_contact_view.html.in"


def dataset():
    all_points=rows(283,"contact")
    pairs={}
    for trial in rows(283,"trial"):
        j=trial["job"]
        sites=[]
        for r in sorted((r for r in all_points if r["job"]==j),key=lambda r:int(r["x"])):
            times=[int(r[k]) for k in POINTS]
            check(times[-1]>=0 if r["status"]=="use" else times[-1]==-1,"effect")
            check(times[:5]==sorted(times[:5]) and times[0]>=0,"causality")
            sites.append(dict(x=int(r["x"]),step=int(r["step"]),status=r["status"],
                              get=int(r["get_ns"]),ack=int(r["ack"]),cut=int(r["cut"]),times=times))
        check([v["x"] for v in sites]==list(range(32,225,32)),"missing sites")
        pairs[j]=dict(sites=sites,mean=round(float(trial["mean_us"])/1000,3),
                      p99=round(float(trial["p99_us"])/1000,3),unloads=int(trial["unloads"]),
                      tail=round(int(trial["tail_B"])/1e9,2))
    check(len(pairs)==10 and len(all_points)==70,"sample size")
    groups=rows(283,"groups")
    fixed=[]
    for arm in (0,1):
        group,=[r for r in groups if r["study"]=="fixed" and int(r["arm"])==arm]
        points=[v for pair in PAIRS[:3] for v in pairs[pair[arm]]["sites"]]
        counts=[sum(0<=v["times"][-1]<=ms*1_000_000 for v in points) for ms in LIMITS]
        check(counts==[int(group["by"+str(ms)]) for ms in LIMITS],"deadline")
        fixed.append(dict(mean=round(float(group["mean_ms"]),2),counts=counts,
                          saved=int(group["saved"]),n=len(points)))
    return dict(pairs=PAIRS,jobs=pairs,limits=LIMITS,fixed=fixed)


def render():
    payload=json.dumps(dataset(),separators=(",",":"),ensure_ascii=False).replace("<",r"\u003c")
    return LAYOUT.read_text(encoding="utf8").replace("__INPUT__",payload)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    doc=render()
    if args.check:check(doc.encode()==DEST.read_bytes(),"refresh first-contact view")
    else:DEST.write_text(doc,encoding="utf8",newline="\n")
    print("first-contact.html",len(doc),"characters")
