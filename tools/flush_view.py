"""Inspect matched inputs and the original order of all observed placement attempts."""
import argparse
import json
from beyond_dispatch import ROOT,rows

DEST=ROOT/"docs/flush.html"


def render():
    payload=[]
    for n in (314,316):
        pipe={(r["job"],r["id"]):r for r in rows(n,"pipeline")}
        windows={(r["job"],r["step"]):r for r in rows(n,"residence")}
        challenge={(r["job"],int(r["visit"])):r for r in rows(316,"challenge")} if n==316 else {}
        attempts={(r["job"],int(r["visit"])):r for r in rows(n,"attempt")}
        for k in range(0,10 if n==314 else 6,2):
            a,b=str(k)+"BM",str(k+1)+"BM"
            route=[]
            for i in sorted(i for j,i in attempts if j==a):
                pair=[]
                for j in (a,b):
                    f=attempts[j,i]
                    win=windows[j,f["step"]]
                    p=pipe.get((j,f["id"]))
                    def ms(x):return round(int(x)/1000000,4) if x!="" else None
                    entry={key:ms(f[key]) if f[key]!="-1" else None for key in ("send","apply","ack","packet","use","exit")}
                    entry.update(status=f["status"],phase=f["phase"],changed=int(f["changed"]),edge=None,
                                 wait=None,wire=None,position=None,sim=None)
                    action=challenge.get((j,i))
                    entry["posted"]=ms(action["posted"]) if action and action["posted"]!="-1" else None
                    if win["sim"]!="-1":entry["sim"]=ms(win["sim"])
                    if f["serial_gap"]!="":entry["position"]=ms(int(f["send"])+int(f["serial_gap"]))
                    if p:
                        entry.update(edge=ms(int(f["send"])+int(p["to_flush"])),wait=ms(p["wait"]),
                                     wire=ms(int(f["send"])+int(p["wire"])))
                    pair.append(entry)
                route.append([i,int(f["x"])//32,int(f["step"]),*pair])
            if len(route)!=(14 if n==314 else 28):raise ValueError("route")
            payload.append([n,k,route])
    data=json.dumps(payload,separators=(",",":"))
    return (ROOT/"tools/flush_view.html.in").read_text(encoding="utf8").replace("__DATA__",data).encode("utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=render()
    if args.check:
        if DEST.read_bytes()!=data:raise ValueError("stale viewer")
    else:DEST.write_bytes(data)
    print(DEST.name,len(data))
