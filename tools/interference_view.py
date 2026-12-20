"""Generate a local, dependency-free comparison from the audited Chronon tables."""
from argparse import ArgumentParser
import json
from beyond_first_visit import ROOT,check,rows

DEST=ROOT/"docs/interference.html"
LAYOUT=ROOT/"tools/interference_view.html.in"
PAIRS={272:["01","23","45","67"],271:["01"],270:["0","1","2"]}


def dataset():
    result=[]
    for n,pairs in PAIRS.items():
        load=lambda name:rows(n,name)
        costs=load("cost")
        trials=load("trial")
        packets=load("packet")
        gates=load("reason") if n==272 else []
        actions=load("action")
        def record(j):
            trial,=[r for r in trials if r["job"]==j]
            phases=[]
            for index in range(-1,6):
                r,=[r for r in costs if int(r["round"])==n and r["job"]==j and int(r["phase"])==index]
                values=[int(r[k])/int(r["n"])/1e6 for k in ("player","unload","outside","engine","rest")]
                check(abs(sum(values)-int(r["work"])/int(r["n"])/1e6)<1e-6,"budget split")
                phases.append(dict(values=[round(v,5) for v in values],total=round(sum(values),3),
                               counts=[int(r[k]) for k in ("submitted","unloading","simulated","sent")]))
            places=[]
            for x in range(32,225,32):
                sel=lambda r:r["job"]==j and int(r["x"])==x
                p,=filter(sel,packets)
                a,=filter(sel,actions)
                reason=next((g["kind"] for g in gates if sel(g)),"")
                pts=[int(v) for v in (a["send"],a["apply"],p["packet"],p["ack"],a["sim"],a["server"],p["cut"])]
                places.append(dict(x=x,points=[round(v/1e6,4) if v>=0 else None for v in pts],
                                   status=p["status"],cause=reason,tid=p["teleport"],saved=int(p["saved"])))
            return dict(j=j,phases=phases,visits=places,p99=round(float(trial["p99_us"])/1000,2),
                        tail=round(int(trial["tail_B"])/1e9,2),saved=sum(p["saved"] for p in places))
        for i,group in enumerate(pairs):
            ordinary=n==272 and group=="67"
            names=[group+"BM",group+"EM"] if n==270 else [v+("BM" if ordinary else "EM") for v in group]
            labels=["原版扫描","空区捷径"] if n==270 else ["原线程池","直接排序"]
            label="原扫描和空区捷径" if n==270 else ("排序诊断" if n==271 else ("普通区域扫描" if ordinary else "空区捷径"))
            result.append(dict(n=n,title=f"{n} · {label} · 第 {i+1 if not ordinary else 1} 对",
                               labels=labels,runs=[record(j) for j in names]))
    return result


def render():
    return LAYOUT.read_text(encoding="utf8").replace("__INPUT__",json.dumps(dataset(),separators=(",",":"),
                  ensure_ascii=False).replace("<",r"\u003c"))


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    doc=render()
    if args.check:check(doc.encode()==DEST.read_bytes(),"refresh interference view")
    else:DEST.write_text(doc,encoding="utf8",newline="\n")
    print("interference.html",len(doc),"characters")
