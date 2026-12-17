"""Reconstruct the success call after possible invalidation at two distinct hook points."""
import gather86_runs as d
from gather86_runs import check,lab
from cross61_report import old,write,cli
from scale59_report import pressure


def verify(rows,job):
    check(len(rows)==121,"timeline")
    bad=job=="bad86"
    for t,row in enumerate(rows):
        stage=min(2,t//40)
        k=t-40*stage
        hd,ud=(2,2) if k in (0,8,16) else (1,0) if k==24 else (0,0)
        seen=16<=t<40 or 56<=t<80
        live=bad or not seen
        # At t=16 both instance paths run first. At t=56 Before fires first.
        instance=(live or t==16) and stage!=2
        success=live and stage!=2 and job!="ref86"
        pipe=int(instance and hd==2)+int(success and hd>0)
        hn=hd-pipe
        un=0 if instance else ud
        due=int(k in (16,24,32))
        expected=dict(t=t,e=1,f=int(stage!=2),live=int(live),
                      source=max(0,2-k//8),hopper=int(k<24),input=int(8<=k<32),
                      progress=k%8 if 8<=k<32 else 0,
                      out=3*stage+min(3,max(0,k//8-1)),cool=8-k%8 if k<32 else 0,
                      before=due,finished=due,hd=hd,hn=hn,ud=ud,un=un,hs=hn if seen else 0,
                      us=un if t>=56 else 0,pipe=pipe,raw=ud-un)
        check(row==expected,f"{job} step {t}: {row} != {expected}")
    return [dict(job=job,**row) for row in rows if row["hd"]]


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv" for j in d.JOBS])
    check(meta["jobs"]==d.JOBS and meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and
          meta["sources"]==d.sources() and meta["generated"]==d.hashes(),"build")
    results=[t for j in d.JOBS for t in verify(pressure(path/(j+".csv")),j)]
    write(dict(summary=results),out)


if __name__=="__main__":
    cli(report)
