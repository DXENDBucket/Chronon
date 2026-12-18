"""Test both terminal deliveries, including the native saves inside the actual events."""
import json
from unittest.mock import patch

import drain170_runs as d
import supply165_report as small
from supply165_report import history,prior,check,write,cli


def work(j,c,rows,chunks):
    n,stacks,_=c
    end=stacks*512
    tail=rows[0]["tail170"]
    for r in rows:
        k=r["step"]
        check(r["tail170"]==tail and r["projected"]==n*int(8<k<end+8*tail and k%8!=0)
              and r["restored"]==n*int(k==end and not tail),"cohort lifetime")
        check(r["products"]==r["made"] and r["checks"]==9*int(r["made"]>0) and
              r["direct"]==r["avoided"]==r["cycled"]==r["prefix"]==r["slots"]==r["retired"]==0,"production")
    check(rows[-1]["pending"]==0 and rows[-1]["issued"]==rows[-1]["completed"] and
          sum(r["made"] for r in rows)==n*64*stacks and sum(r["added"] for r in rows)==n*64*(stacks-1),
          "completion")
    return dict(job=j,n=n,chunks=chunks,stacks=stacks,tail=tail,**{key:sum(r[key] for r in rows) for key in
                 ("made","attempts","moved","direct","cycled","turns","marks","dirty","writes","synced",
                  "pipe_exit","press_exit","restored","projected","checks","views","products","exports","items","retired")})


def report(root,out):
    path=root/"boundary"
    m=json.loads((root/"runs/manifest.json").read_text())
    check(set(m["boundary"])=={j+".dat" for j in d.JOBS} and d.lab.manifest(path)==m["boundary"],"files")
    observations=[]
    jobs=[]
    ref=small.read(small.old.d.EXP/"boundary/0A149P.dat")
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            check(rows[0]["tail170"]==1,"no candidate")
            jobs.append(work(j,c,rows,d.CHUNKS))
            for r in rows:
                k=r["step"]
                count=r["encodes"]
                check(r["cuts"]==count and (0<r["learned"]<=128*count and r["repeated"]>0
                      if count else r["learned"]==r["repeated"]==0),"dictionary")
                def size(step):
                    return (max(0,step//8-1)+63)//64
                a,b=size(k-1),size(k)
                extra=k in small.old.CUTS
                check(r["exports"]==count*64+6*extra and
                      r["items"]-3*(a+b)*extra in {64*(a*i+b*(count-i)) for i in range(count+1)},"export")
            _,obs=small.compare(small.read(path/(j+".dat")),ref,"C")
            observations.extend(dict(job=j,**r) for r in obs)
    write(dict(work=jobs,observations=observations),out)


if __name__=="__main__":
    cli(report)
