"""Retain the observed centre latency and simulation. Move only recorded sends."""
from collections import defaultdict
from pathlib import Path
from revision290_report import rows,write,cli,check


def report(root,out):
    tables=defaultdict(list)
    base=root.parent
    def load(n,name):
        return rows(base/str(n)/(name+".csv"))
    for v in load(292,"window"):
        a={k:int(x) for k,x in v.items() if k!="job" and x}
        first=max(0,a["full_ns"])
        advance=0
        if a["send"]>=0:
            check(a["send_ns"]>=first and a["send_margin"]==a["elapsed"]-a["send_ns"],"causality")
            advance=a["send_ns"]-first
        margin=a.get("margin")
        check((margin is not None)==bool(a["accepted"]),"matching")
        moved=int(margin is not None and margin+advance>0)
        simulated=int(a["sim"]>=0)
        tables["slot"].append(dict(job=v["job"],step=a["step"],x=a["x"],dwell=a["dwell"],
            phase=a["phase"],gap=a["revisit"],full=int(a["full"]>=0),sent=int(a["send"]>=0),
            same=int(a["send"]==0),accepted=a["accepted"],advance_ns=advance,timely=a["timely"],
            moved=moved,robust=int(margin is not None and margin+advance>5_000_000),
            sim=simulated,joint=a["joint"],possible=moved*simulated))
    check(len(tables["slot"])==1953,"visits")
    for label,jobs in (("closed","024"),("original","6"),("copy","135")):
        for phase in range(1,6):
            group=[v for v in tables["slot"] if v["job"][0] in jobs and v["phase"]==phase]
            tables["limit"].append(dict(series=label,phase=phase,n=len(group),
                **{k:sum(r[k] for r in group) for k in list(group[0])[6:]}))
    use={(r["job"],r["x"]):r for r in load(281,"contact")}
    for v in load(281,"door"):
        a=use[v["job"],v["x"]]
        check(a["send"]==v["send"] and a["publish"]==v["full"],"different trace")
        t=int(v["next_pass"])
        tables["head"].append(dict(job=v["job"],x=v["x"],status=a["status"],to_mark=int(v["send"])-
            int(v["full"])-t-int(v["selection"]),wait=t,ack_blocked=v["ack_blocked"],
            select_ns=v["selection"],ack=a["ack"],packet=a["packet"],
            lead=int(a["packet"])-int(a["ack"]),effect=a["effect"]))
    check(len(use)==len(tables["head"])==14,"first lap")
    write(tables,out)


if __name__=="__main__":cli(report)
