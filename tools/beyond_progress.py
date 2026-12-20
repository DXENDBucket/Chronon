"""Rebuild the Beyond Progress archive offline, including the independent gameplay suites."""
import argparse
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify
from beyond_readiness import load
import progress_view


def summary():
    n=missed=over=windows=fail=0
    for exp in (245,246,247,249):
        rows=[r for r in load(exp,"timing") if r["scope"]=="loop" and r["scene"]==r["part"]=="all"]
        jobs={r["job"] for r in rows}
        capacity=load(exp,"capacity")
        stock=load(exp,"stock")[1:]
        if (not jobs or len(rows)!=len(jobs) or len(capacity)!=6*len(rows)
            or {v["job"] for v in stock}!=jobs or len(stock)!=len(rows)
            or any(int(v["physical"])!=40960 or int(v["native"]) for v in stock)
            or any((int(v["checks"]),int(v["sent"]),int(v["n"]))!=(98304,40960,768) for v in rows)):
            raise ValueError(f"round {exp}, incomplete paid trial")
        n+=len(rows)
        missed+=sum(int(v["over50"]) for v in rows)
        over+=sum(int(v["exceeded"]) for v in capacity)
        windows+=4*len(capacity)
        fail+=sum(int(v["sustained"]) for v in capacity)
    for r in load(247,"pairs"):
        if r["scope"]=="all":
            print(r["pair"],round(float(r["off"]),1),"->",round(float(r["live"]),1),"us")
    print(n,"paid trials,",768*n,"intervals,",missed,"over 50ms,",over,"of",windows,
          "windows over 1600ms,",fail,"sustained")
    print(len(load(248,"boots")),"Demo 12 server sessions")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    cache=ROOT/".local"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        verify(Path(tmp),("opportunity244","dispatch245","handoff246","quiet247","play248","budget249"),244,{})
    if progress_view.render()!=progress_view.PAGE.read_bytes():
        raise ValueError("different progress timeline")
    summary()
