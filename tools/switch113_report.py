"""Do not advance a later group before an earlier callback has observed and modified it."""
import switch113_runs as d
from view96_report import read,check,cli,write


def groups(k):
    return int(9<=k<=15 or 25<=k<=31)+int(10<=k<=15 or 18<=k<=24 or 26<=k<=31)


def verify(host,candidate):
    for j,rows in zip(d.JOBS,(host,candidate),strict=True):
        d.view.validate(rows,j)
    for a,b in zip(host,candidate,strict=True):
        k=a["step"]
        g=groups(k)
        check(b["bulk"]==g and b["turns"]==(2048-1024*g if k<32 else 9 if k==32 else 0),"dispatch")
        check(b["hits"]==(512 if k in (8,9,16,17,24,25) else 3 if k==32 else 0),"moves")
        check(b==dict(a,turns=b["turns"],bulk=b["bulk"],hits=b["hits"]),"same tick")
        check(b["seen"]==(6 if k==16 else -1),"early read")
        if k==16:
            check(b["later"]==b["remaining"]==0,"post-removal")
        if k==17:
            check(b["later"]==0 and b["remaining"]==1 and b["made"]==511,"refill")
    return [{k:r[k] for k in ("step","hits","bulk","turns","seen","later","remaining","made",
            "total","order","checksum")} for r in candidate[::8]]


def report(root,out):
    write(dict(summary=verify(*read(root,d))),out)


if __name__=="__main__":
    cli(report)
