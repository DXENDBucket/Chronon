"""Offline player timeline. Keep server and client time bases separate."""
import argparse
import json
from beyond_first_visit import ROOT,rows,check
from ground277_report import PAIRS

DEST=ROOT/"docs/confirmation.html"
LAYOUT=ROOT/"tools/confirmation_view.html.in"


def dataset():
    data={}
    for n in (275,276,277):
        names=["packet","reason","action","gaps"]
        names+=["station","moves"] if n<277 else ["cells"]
        src={name:rows(n,name) for name in names}
        for trial in rows(n,"trial"):
            j=trial["job"]
            sites=[]
            for x in range(32,225,32):
                def select(name):
                    return [r for r in src[name] if r["job"]==j and int(r["x"])==x]
                def one(name):
                    r,=select(name)
                    return r
                p,r,a,g=map(one,("packet","reason","action","gaps"))
                check(r["status"]==p["status"] and p["saved"]==a["saved"],"result")
                points=[int(v) for v in (a["send"],a["apply"],p["ack"],p["packet"],a["sim"],a["server"],p["cut"])]
                entry=dict(x=x,status=p["status"],kind=r["kind"],id=int(p["teleport"]),
                    get=round(int(g["get_ns"])/1e6,3),saved=int(a["saved"]),
                    times=[None if v<0 else round(v/1e6,4) for v in points])
                if n==277:
                    entry.update(cells=int(one("cells")["served"]))
                else:
                    s=one("station")
                    moves=[[int(v["tick"]),v["source"],v["tag"],int(v["before"]),
                            round(float(v["after"]),5)] for v in select("moves")]
                    check(len(moves)==int(s["gates"]),"ticks")
                    entry.update(moves=moves,falls=int(s["fall"]),known=int(s["last_id"]))
                sites.append(entry)
            data[str(n)+j]=dict(job=j,sites=sites,mean=round(float(trial["mean_us"])/1000,3),
                                tail=round(int(trial["tail_B"])/1e9,2))
    pairs=[[str(n)+"0"+s+"M" for n in (275,276)] for s in "BE"]+[
        ["277"+a,"277"+b] for a,b in PAIRS]
    check(set(data)=={j for pair in pairs for j in pair},"trial coverage")
    return dict(pairs=pairs,data=data)


def render():
    payload=json.dumps(dataset(),separators=(",",":"),ensure_ascii=False).replace("<",r"\u003c")
    return LAYOUT.read_text(encoding="utf8").replace("__INPUT__",payload)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    doc=render()
    if args.check:check(doc.encode()==DEST.read_bytes(),"refresh confirmation view")
    else:DEST.write_text(doc,encoding="utf8",newline="\n")
    print("confirmation.html",len(doc),"characters")
