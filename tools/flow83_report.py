"""Compare both notification paths with the actual hopper and source dirty calls."""
import flow83_runs as d
from flow83_runs import check,lab
from cross61_report import old,write,cli
from scale59_report import pressure


def verify(rows,job,control):
    check(len(rows)==len(control)==121,"timeline")
    stale=job=="stale83"
    totals=[]
    for t,row in enumerate(rows):
        stage=min(2,t//40)
        k=t-40*stage
        live=stale or not 56<=t<80
        active=job!="observe83" and live and stage!=2
        # Calls on the same step in the independent reference instrumented the untuned containers.
        hd=control[t]["hd"]
        ud=control[t]["ud"]
        check((hd,ud)==((2,2) if k in (0,8,16) else (1,0) if k==24 else (0,0)),"dirty phase")
        hn,un=(int(hd>0),0) if active else (hd,ud)
        due=int(k in (16,24,32))
        expected=dict(t=t,e=1,f=int(stage!=2),live=int(live),
                      source=max(0,2-k//8),hopper=int(k<24),input=int(8<=k<32),
                      progress=k%8 if 8<=k<32 else 0,
                      out=3*stage+min(3,max(0,k//8-1)),cool=8-k%8 if k<32 else 0,
                      before=due,finished=due,hd=hd,hn=hn,ud=ud,un=un,hs=hn if 56<=t<80 else 0,
                      us=un if t>=56 else 0,pipe=hd-hn,raw=ud-un)
        check(row==expected,f"{job} step {t}: {row} != {expected}")
    for stage in range(3):
        part=rows[40*stage:40*(stage+1)]
        totals.append(dict(job=job,stage=stage,**{k:sum(t[k] for t in part) for k in
            ("hd","hn","ud","un","before","finished","hs","us","pipe","raw")}))
    return totals


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv" for j in d.JOBS])
    check(meta["jobs"]==d.JOBS and meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and
          meta["sources"]==d.sources() and meta["generated"]==d.hashes(),"build")
    data={j:pressure(path/(j+".csv")) for j in d.JOBS}
    results=[t for j,rows in data.items() for t in verify(rows,j,data["observe83"])]
    write(dict(summary=results),out)


if __name__=="__main__":
    cli(report)
