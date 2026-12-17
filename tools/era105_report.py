"""Observe the exact read cutoff around a callback that replaces the next barrel."""
import era105_runs as d
from view96_report import read,check,cli,write


def verify(host,fast):
    for j,rows in zip(d.JOBS,(host,fast),strict=True):
        d.view.validate(rows,j)
    for a,b in zip(host,fast,strict=True):
        k=a["step"]
        check(a["reused"]==0 and b["reused"]==13*int(k==16),"binding")
        check(a["spill"]==a["swapped"]==int(k==16),"edits")
        check(b["live"]==int(k<16) and b["turns"]==(2048 if k<=8 else 9 if k==16 else 0),"dispatch")
        check(b["bulk"]==(k-8 if 8<k<16 else 0),"quiet")
        check(b==dict(a,**{q:b[q] for q in ("turns","hits","bulk","reused")}),"trajectory")
        if k==16 and a["id"]==5:
            check(a["output"]==1,"new barrel")
    return [{k:v for k,v in r.items() if k!="id"} for r in fast[5::8]]


def report(root,out):
    write(dict(summary=verify(*read(root,d))),out)


if __name__=="__main__":
    cli(report)
