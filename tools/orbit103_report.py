"""Compare the entire observation stream, including the seven quiet ticks after an escaped stack."""
import orbit103_runs as d
from view96_report import read,check,cli,write


def verify(p,c):
    for rows,j in zip((p,c),d.JOBS,strict=True):
        d.view.validate(rows,j)
    for x,y in zip(p,c,strict=True):
        k=x["step"]
        expected=k%8 if (9<=k<=15 or 25<=k<=31) else 0
        check(x["bulk"]==x["turns"]==x["hits"]==0,"host")
        check(y["bulk"]==expected and y["turns"]==(0 if expected or k>32 else 9 if k==32 else 2048),"phase")
        check(y==dict(x,turns=y["turns"],hits=y["hits"],bulk=expected),"state")
        check(y["hits"]==(1024 if k in (8,16,24) else 3 if k==32 else 0),"admission")
        if x["id"]==0 and 16<=k<24:
            check(x["work"]==x["input"]==0 and x["reserve"]==1,"escape")
    return [{k:v for k,v in r.items() if k!="id"} for r in c[::8]]


def report(root,out):
    write(dict(summary=verify(*read(root,d))),out)


if __name__=="__main__":
    cli(report)
