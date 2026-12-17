"""Reconstruct time debt and future counts from the unaltered long-run trace."""
import guard108_runs as long
import batch107_report as base
from batch107_report import check

EXP=long.lab.ROOT/"experiments/109"


def trace():
    (job,c,rows,clock,encode,gc,setup),=base.read(long.EXP,long)
    base.overlay(rows,encode,list(base.clocks(clock,gc)))
    debt=0
    for row in rows:
        debt=max(0,debt+row["wall_ns"]-50_000_000)
        row["debt"]=debt
    return rows


def next_clear(rows,stop):
    # Cumulative successful completions do not identify which writes finished.
    result=[-1]*stop
    index=-1
    for i in range(stop-1,-1,-1):
        if rows[i]["outstanding"]==0 and rows[i]["debt"]==0:
            index=i
        result[i]=index
    return result
