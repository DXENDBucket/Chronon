"""Compare the new witnesses to the prior uninstrumented state."""
import dense99_runs as d
from view96_report import read,check,cli,write


def verify(a,b):
    d.view.validate(b,d.JOBS[0])
    check(all(all(c[k]==v for k,v in p.items()) for p,c in zip(a,b,strict=True)),"prior host state")
    selected=b[::8]
    first=selected[8]
    check(first["target"]==0 and first["source"]==1,"capabilities")
    check((first["marks"],first["inventory"],first["path"])==(3,10101,123),"mark path")
    check(first["prior"]==0 and first["from"]==4 and not first["pipe_alias"] and not first["source_alias"],"identity")
    return [{k:r[k] for k in ("step","target","source","marks","inventory","path","prior","from",
                               "pipe_alias","source_alias","pipe","raw","input","cool","work")}
            for r in selected]


def report(root,out):
    host,_=read(d.view.EXP,d.view)
    rows,=read(root,d)
    write(dict(summary=verify(host,rows)),out)


if __name__=="__main__":
    cli(report)
