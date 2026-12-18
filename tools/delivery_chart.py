"""Offline explorer for the same 880 ticks across all high-load pairs, with GC alignment bounds."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch
import scale147_runs as original
import series150_runs as joint
import stream154_runs as views
from scale147_report import history,prior,wide,check

ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=Path(__file__).with_name("delivery_chart.html")


def overlap(a,b,pauses):
    # The intersection of all possible positions is certain. The envelope is an upper bound.
    # Merge first so that nearby uncertainty intervals can never be counted twice.
    def length(left,right):
        total=0
        cursor=a
        for p,q in sorted((t[left],t[right]) for t in pauses if t["begin_lo"]<b and t["end_hi"]>a):
            total+=max(0,min(b,q)-max(cursor,p))
            cursor=max(cursor,q)
        return total
    return length("begin_hi","end_lo"),length("begin_lo","end_hi")


def ticks():
    for module,annotate in ((original,original.wide.annotate),(joint,joint.annotate),(views,views.annotate)):
        with patch.object(module.batch,"annotate",annotate):
            for job,c,rows,clock,enc,gc,_ in history.read(module.EXP,prior.driver(module)):
                pauses=list(history.clocks(clock,gc))
                wide.overlay(rows,enc,pauses)
                data=[]
                for r in rows[121:1001]:
                    k=r["step"]
                    a=r["begin_ns"]
                    b=a+r["wall_ns"]
                    check(r["made"]==c[0]*int(k%8==0) and r["added"]==64*c[0]*int(k==512),"phase")
                    lo,hi=overlap(a,b,pauses)
                    ranges=[overlap(e["begin_ns"],e["end_ns"],pauses) for e in enc
                            if e["step"]==k and e["inside"]]
                    certain=sum(x for x,_ in ranges)
                    possible=sum(y for _,y in ranges)
                    check(0<=certain<=lo<=hi<=b-a and certain<=possible<=min(r["encode_ns"],hi),"GC bounds")
                    data.append([r["wall_ns"],r["blocks_ns"],r["encode_ns"],r["encodes"],
                                 r["cpu1"]-r["cpu0"],lo,hi,certain,possible])
                check(len(data)==880,"span")
                yield job,data


def render():
    data=dict(ticks())
    check(len(data)==18,"independent runs")
    page=TEMPLATE.read_text(encoding="utf8")
    check(page.count("@DATA@")==1,"template")
    return page.replace("@DATA@",json.dumps(data,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.write_bytes(render())
