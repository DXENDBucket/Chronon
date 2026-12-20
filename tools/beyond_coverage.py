"""Re-run the Beyond Coverage reports, compare complete tables and audit final inventories."""
import argparse
import csv
from pathlib import Path
import tempfile
from beyond_objects import verify,ROOT
import client11_report
import cooperative228_report
import coverage_view

ROUNDS=(226,227,230,231,232,233,234)


def summary():
    total=slow=windows=over=sustained=0
    for n in ROUNDS:
        folder=ROOT/"experiments"/str(n)
        def load(stem):
            with (folder/(stem+".csv")).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        timing=[row for row in load("timing") if (row["scene"],row["part"],row["scope"])==("all","all","loop")]
        capacity=load("capacity")
        stock=load("stock")
        if not timing or len(timing)*6!=len(capacity) or len(timing)!=len(stock)-1 or any(
                int(t["n"])!=768 for t in timing) or any(
                int(t["physical"])!=40960 or int(t["native"])!=0 for t in stock[1:]):
            raise ValueError(f"round {n}: incomplete workload")
        misses=sum(int(t["over50"]) for t in timing)
        high=sum(int(t["exceeded"]) for t in capacity)
        full=sum(int(t["sustained"]) for t in capacity)
        print(n,len(timing),"runs,",misses,"over 50ms,",high,"windows,",full,"sustained")
        total+=len(timing)*768
        slow+=misses
        windows+=4*len(capacity)
        over+=high
        sustained+=full
    print(f"{total//768} paid server trials, {total} complete intervals, {slow} over 50 ms, "
          f"{windows} windows, {over} over budget, {sustained} sustained")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),("witness226","hot227"),226,{})
        cooperative228_report.verify(ROOT/"experiments/228/runs")
        client11_report.verify()
        verify(Path(tmp),("near230","uniform231","steady232","pace233","retry234"),230,{})
    if coverage_view.render()!=coverage_view.PAGE.read_bytes():
        raise ValueError("different 230 decision map")
    summary()
