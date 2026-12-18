"""Inspect the split delivery and explicitly charge the two different retirement moments."""
import json
import partition144_runs as d
from borrow141_report import history,prior,cargo,check,boundaries,write,cli
from group142_report import full,pairs


def verify(rows,c,local):
    n=c[0]
    cargo.verify(rows,c,"C")
    for row in rows:
        k=row["step"]
        ready=row["made"]
        check(row["checks"]==9*int(ready>0),"observations")
        expected=(ready if k<544 else n-2 if k==544 and local else n//2 if k==544
                  else n-4 if ready and local else 0)
        check(row["products"]==expected,"number of compact deliveries "+str(k))
        check(row["retired"]==int(k==544)*(4 if local else n),"unplanned exposure")
        if k>544 and not local:
            check(row["exports"]==row["items"]==0,"escaped save")
    return dict(compact=sum(r["products"] for r in rows),retired=rows[544]["retired"],
                wall_us=rows[544]["wall_ns"]/1000,blocks_us=rows[544]["blocks_ns"]/1000,
                alloc_B=rows[544]["alloc_B"],encodes=rows[544]["encodes"],possible=rows[544]["possible"])


def report(root,out):
    path=root/"boundary"
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(meta["boundary"]==d.lab.manifest(path) and set(meta["boundary"])=={j+".dat" for j in d.JOBS},"files")
    result=prior.tables(root,d,policy=lambda job:"C")
    events=[]
    groups=[]
    snaps=[]
    for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
        history.overlay(rows,enc,list(history.clocks(clock,gc)))
        events.append(dict(job=j,**verify(rows,c,j.endswith("C"))))
        snaps.extend(dict(job=j,**r) for r in boundaries((path/(j+".dat")).read_bytes()))
        for mode,part in (("before",rows[121:544]),("after",rows[545:1001])):
            groups.append(dict(job=j,period=mode,**prior.prev.stats([r for r in part if r["made"]])))
    write(dict(**result,charged=list(full(root,result)),pairs=pairs(result),
               escape=events,deliveries=groups,boundaries=snaps),out)


if __name__=="__main__":
    cli(report)
