"""Recompute the Beyond Chunks reports from tracked data. No game installation required."""
import argparse
import csv
from pathlib import Path
import tempfile

from beyond_objects import verify,ROOT
import chunk_view
import client221_report
import factory222_report
import witness_view


def archive_summary():
    total=slow=windows=over=sustained=0
    for number in (219,220,223,224,225):
        root=ROOT/"experiments"/str(number)
        def load(name):
            with (root/(name+".csv")).open(encoding="utf8",newline="") as f:
                return list(csv.DictReader(f))
        rows=[r for r in load("timing") if (r["scene"],r["scope"],r["part"])==("all","loop","all")]
        capacity=load("capacity")
        stock=load("stock")
        if (len(rows)*6!=len(capacity) or len(rows)!=len(stock)-1 or
            any(int(r["n"])!=768 for r in rows) or
            any(int(s["physical"])!=40960 or int(s["native"])!=0 for s in stock[1:])):
            raise ValueError(f"incomplete run {number}")
        total+=sum(int(r["n"]) for r in rows)
        slow+=sum(int(r["over50"]) for r in rows)
        windows+=4*len(capacity)
        over+=sum(int(r["exceeded"]) for r in capacity)
        sustained+=sum(int(r["sustained"]) for r in capacity)
    print(f"{total//768} independent server trials, {total} intervals, {slow} over 50 ms, "
          f"{windows} windows, {over} over budget, {sustained} sustained")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as folder:
        verify(Path(folder),("cover219","scan220"),219,{})
        client221_report.verify()
        factory222_report.verify(ROOT/"experiments/222/runs")
        verify(Path(folder),("subset223","cells224","cross225"),223,{})
    for view in (chunk_view,witness_view):
        if view.render()!=view.PAGE.read_bytes():
            raise ValueError(f"different explorer {view.PAGE.name}")
        print(view.PAGE.name,"matched")
    archive_summary()
