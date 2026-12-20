"""Rebuild Beyond Readiness from the published traces without launching the game."""
import argparse
import csv
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify
import relay237_report
import client12_report
import readiness_view


def load(n,stem):
    with (ROOT/"experiments"/str(n)/(stem+".csv")).open(encoding="utf8",newline="") as stream:
        return list(csv.DictReader(stream))


def summary():
    samples=late=windows=over=sustained=0
    for n in (236,239,241,242,243):
        stock=load(n,"stock")
        loops=[v for v in load(n,"timing") if (v["scope"],v["scene"],v["part"])==("loop","all","all")]
        capacity=load(n,"capacity")
        jobs={v["job"] for v in loops}
        if not loops or len(loops)!=len(jobs) or len(jobs)*6!=len(capacity) or (
            jobs!={v["job"] for v in stock[1:]} or any(int(v["physical"])!=40960 or int(v["native"])
            for v in stock[1:]) or any(int(v["n"])!=768 for v in loops)):
            raise ValueError(f"round {n}, incomplete paid trial")
        misses=sum(int(v["over50"]) for v in loops)
        high=sum(int(v["exceeded"]) for v in capacity)
        four=sum(int(v["sustained"]) for v in capacity)
        print(n,len(loops),"runs,",misses,"over 50ms,",high,"windows,",four,"sustained")
        samples+=len(loops)*768
        late+=misses
        windows+=len(capacity)*4
        over+=high
        sustained+=four
    print(f"{samples//768} paid servers, {samples} complete intervals, {late} over 50ms, "
          f"{over}/{windows} over budget, {sustained} sustained")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),("unload235","life236"),235,{235:"witness.json"})
        relay237_report.verify(ROOT/"experiments/237/runs")
        client12_report.verify(ROOT/"experiments/238/runs")
        verify(Path(tmp),("direct239","flow240","layer241","player242","full243"),239,{})
    if readiness_view.render()!=readiness_view.PAGE.read_bytes():
        raise ValueError("different 236 timeline")
    summary()
