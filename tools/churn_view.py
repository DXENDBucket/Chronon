"""Offline station-by-station timeline, with a separate three-pair storage comparison."""
from pathlib import Path
import argparse
import csv
import json

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"docs/churn.html"
TEMPLATE=Path(__file__).with_suffix(".html.in")


def rows(n,name):
    with (ROOT/f"experiments/{n}/{name}.csv").open(encoding="ascii") as f:
        return list(csv.DictReader(f))


def key(r):
    return r["job"],r["step"]


def portals():
    detail={key(v):v for v in rows(290,"window")}
    use={key(v):v for v in rows(290,"action")}
    locations={}
    for line in rows(290,"chain"):
        job,t=key(line)
        a=detail[job,t]
        r={k:int(v) for k,v in line.items() if k!="job"}
        pos=locations.setdefault(job,{}).setdefault(line["x"],[])
        events=[]
        def event(name,ns):
            if ns is not None:events.append([name,round(ns/1e6,4)])
        event("移动命令",0)
        for k,title in (("read_at","待写内容" if r["kind"]==3 else "区域读取"),
                        ("decode_at","反序列化返回")):
            if r[k]>=0:event(title,r[k]-r["at"])
        for k,title in (("full_ns","发布 FULL"),("send_ns","发送中心"),("sim_ns","中心参与模拟")):
            if int(a[k])>=0:event(title,int(a[k]))
        if a["margin"]:event("客户端应用",int(a["elapsed"])-int(a["margin"]))
        event("下一条命令",int(a["elapsed"]))
        proof=use.get((job,t))
        if proof:
            for k,title in (("ack","位置确认"),("packet","服务端处理用物"),("use","实际放成")):
                if int(proof[k])>=0:event(title,int(proof[k]))
        times={k:round((r["at"]-r[k])/1e6,2) if r[k]>=0 else None for k in ("prev_unload","prev_commit")}
        pos.append(dict(**{k:r[k] for k in ("step","dwell","revisit","unloaded","kind","version","previous",
                "match","equal","sections","mask","joint","applied","update")},**times,
                sim=int(a["sim"])>=0,status=proof["status"] if proof else "",events=sorted(events,key=lambda e:e[1])))
    if len(detail)!=434 or len(use)!=28 or any(len(s)!=31 for loc in locations.values() for s in loc.values()):
        raise ValueError("missing visit")
    return locations


def render():
    pairs=[]
    for v in rows(292,"groups"):
        if v["phase"]!="-1" or v["study"] not in ("closed","original"):continue
        pairs.append(dict(series=v["study"],arm=int(v["arm"]),n=int(v["n"]),mean=round(float(v["mean_ms"]),2),
            hits=int(v["store_hits"]),reads=int(v["store_reads"]),
            ms=[round(int(v["store_"+k])/1e6,2) for k in ("miss","prepare","copy")]))
    if len(pairs)!=4:raise ValueError("paired study")
    data=json.dumps(dict(pairs=pairs,stations=portals()),ensure_ascii=False,separators=(",",":"))
    return TEMPLATE.read_text(encoding="utf8").replace("__RECORDS__",data.replace("<",r"\u003c"))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    doc=render()
    if p.parse_args().check:
        if doc.encode()!=DEST.read_bytes():raise ValueError("regenerate churn.html")
    else:DEST.write_text(doc,encoding="utf8",newline="\n")
    print(DEST.name,len(doc),"characters")
