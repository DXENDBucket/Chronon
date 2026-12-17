"""Preserve the first observed dirty divergence while comparing independent power and event effects."""
import serve98_runs as d
from view96_report import read,write,cli,check


def verify(p,c,x):
    samples=[]
    for rows,j in zip((p,c,x),d.JOBS,strict=True):
        d.view.validate(rows,j)
    check(c==p,"trace")
    for a,b in zip(p,x,strict=True):
        k,i=a["step"],a["id"]
        check(a["turns"]==(2048 if k<16 else 9 if k==16 else 0),"cursor")
        check(a["power"]==int(i!=6 or k not in (16,17,18)),"adjacent")
        if k==16:
            check((a["before"],a["made"])==(1022,1021) and a["output"]==int(i not in (0,2,6)),"production")
            check(a["first"]==a["second"]==1 and b==dict(a,first=0,second=0),"stale control")
        else:
            check(a==b and a["first"]==a["second"]==-1,"drift")
        if i==6:
            samples.append(dict(step=k,power=a["power"],work=a["work"],output=a["output"],made=a["made"],
                                turns=a["turns"],first=a["first"],second=a["second"],
                                stale_first=b["first"],stale_second=b["second"]))
    return samples


def report(root,out):
    write(dict(summary=verify(*read(root,d))),out)


if __name__=="__main__":
    cli(report)
