"""Reject a different inventory, cooldown, dirty-stage or event order even if all items arrive."""
import delta100_runs as d
import dense99_report as old
from view96_report import read,check,cli,write


def verify(a,p,c):
    check([dict(r,hits=0) for r in a]==p,"host")
    for u,v in zip(p,c,strict=True):
        k=u["step"]
        check(v["turns"]==(2048 if k<16 else 9 if k==16 else 0),"dispatch")
        check(v["hits"]==(1024 if k==8 else 3 if k==16 else 0),"specialization")
        # The stack origins themselves must differ on the specialized branch.
        check(v==dict(u,turns=v["turns"],hits=v["hits"],path=1 if k==8 else 0),"observable trace")
    return [{k:r[k] for k in ("step","turns","hits","marks","inventory","prior","from","pre",
                              "post","held","made","total","cool","order")} for r in c[::8]]


def report(root,out):
    a,=read(d.witness.EXP,d.witness)
    write(dict(summary=verify(a,*read(root,d))),out)


if __name__=="__main__":
    cli(report)
