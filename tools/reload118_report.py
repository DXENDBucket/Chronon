"""Check the actual occupied slot, including a delayed write through a retained ItemStack."""
from view96_report import read,check,write,cli
import reload118_runs as d


def verify(host,cached,stale):
    results=[]
    bad=[]
    for j,rows in zip(d.JOBS,(host,cached,stale),strict=True):
        d.validate(rows,j)
        for k in range(41):
            frame=rows[k*1024:(k+1)*1024]
            results.append(dict(job=j,step=k,made=sum(bool(t["after"]) for t in frame),
                reads=frame[0]["reads"],skips=frame[0]["skips"],prefix=frame[8]["prefix"],
                slot0=frame[0]["slot0"],retained=frame[1]["slot0"],caller=frame[3]["slot0"],
                replaced=frame[4]["slot0"],new=frame[7]["prefix"]))
    for p,c,x in zip(host,cached,stale,strict=True):
        fields=set(p)-{"prefix","reads","skips","save_ns"}
        check(all(p[k]==c[k] for k in fields),"cached")
        for r in (p,c,x):
            check(sum(r[k] for k in ("source","hopper","input","out","held"))==1478+63*int(r["id"]==7),"mass")
        if x["slot0"]!=p["slot0"]:
            bad.append(dict(step=x["step"],station=x["id"],host=p["slot0"],stale=x["slot0"],
                            host23=p["slot23"],stale23=x["slot23"]))
    check(cached[13*1024+8]["prefix"]==23 and cached[16*1024+7]["prefix"]==24,"owned")
    check(not cached[16*1024+2]["after"] and cached[17*1024+2]["after"],"retry")
    check({r["station"] for r in bad}=={0,1} and bad[0]["step"]==16
          and min(r["step"] for r in bad if r["station"]==1)==24,"negative control")
    return dict(summary=results,differences=bad)


def report(root,out):
    write(verify(*read(root,d)),out)


if __name__=="__main__":
    cli(report)
