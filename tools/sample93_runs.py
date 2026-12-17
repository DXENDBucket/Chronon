"""Replay only the real formal, unsampled, optimized traces. No new timers."""
from pathlib import Path
import off92_report as base
from off92_report import check,old,d

EXP=d.lab.ROOT/"experiments/93"


def traces():
    meta,data=base.read(d.EXP)
    base.analyze(meta,data)
    for j,(rows,_) in data.items():
        if not j.endswith("C"):
            continue
        part=rows[base.LO:base.HI]
        check(len(part)==360 and sum(bool(r["made"]) for r in part)==45,"formal")
        yield j,[(bool(r["made"]),r["wall_ns"]-r["blocks_ns"],r["blocks_ns"]) for r in part]
