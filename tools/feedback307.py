"""Pair travelling player's live batch counters with offline replacement observations."""
from visit255_report import check

BAND=5_000_000


def pending(frames,ns,epoch):
    # Never include this pass's own packet or a future send.
    delta=[r["epoch"]-epoch for r in frames if r["sent"]<ns]
    return sum(t>BAND for t in delta),sum(t>=-BAND for t in delta)


def audit(t,j,events):
    frames=[r for r in t["frame"] if r["job"]==j]
    check(all(a["sent"]<b["sent"] and a["epoch"]<=b["epoch"] for a,b in zip(frames,frames[1:])),
          "centre order")
    who,={e["b"] for e in events if e["event"]=="regular" and e["x"]>0}
    clock=[e for e in events if e["event"] in ("regular","extra") and e["b"]==who]
    service=[r for r in t["pass"] if r["job"]==j and r["player"]=="away"]
    for r,e in zip(service,clock,strict=True):
        check((e["ns"],e["step"],int(e["event"]=="extra"))==(r["ns"],r["step"],r["extra"]),"sender clock")
        if not 129<=r["step"]<=768:continue
        low,high=pending(frames,e["ns"],e["epoch"])
        t["feedback"].append(dict(job=j,step=e["step"],ns=e["ns"],extra=r["extra"],
            unacked=r["unacked"],cap=r["cap"],sent=r["sent"],rate=r["rate"],low=low,high=high))
