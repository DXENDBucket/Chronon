"""Check actual snapshot contents, escape at a split commit and every scheduled delivery."""
import gzip
import json

import borrow141_runs as d
import cargo133_report as cargo
from cargo133_report import history,prior,check,write,cli
from line48_report import inventory

EXPECTED={"new":65,"past":64,"current":67,"waiting":66,"restored":66,"replaced":67,"final":128}


def boundaries(data):
    tag=d.old.nbt.compound(gzip.decompress(data))
    check(set(tag)=={k.encode() for k in EXPECTED},"checkpoints")
    for name,n in EXPECTED.items():
        tp,body=tag[name.encode()]
        slots=inventory(body)
        check(tp==10 and slots=={i:("minecraft:stone",min(n-i*64,64)) for i in range((n+63)//64)},
              "snapshot "+name)
        yield dict(name=name,units=n,slots=len(slots),occupied_last=slots[len(slots)-1][1])


def verify(rows,config,packed,borrow,chunks=16):
    n,stacks,_=config
    cargo.verify(rows,config,"C")
    for r in rows:
        k=r["step"]
        want=n if 16<=k<=stacks*512+8 and k%8==0 else 0
        at_release=borrow and k==544
        live=packed and (not borrow or k<=544)
        check(r["checks"]==9*int(want>0),"observation count")
        check(r["products"]==(want//(2 if at_release else 1) if live else 0),"compact publications "+str(k))
        check(r["retired"]==n*int(at_release and packed),"escaped at wrong time")
        extra=2 if borrow and k in (528,544) else 0
        if not live:
            check(r["exports"]==r["items"]==0,"unexpected exports")
        else:
            # The borrow may be earlier than a chunk capture on step 544.
            check(n%chunks==0,"occupancy")
            low=extra if at_release else extra+r["encodes"]*(n//chunks)
            check(low<=r["exports"]<=extra+r["encodes"]*(n//chunks) and
                  0<=r["items"]<=stacks*r["exports"],"export volume")
            if not at_release:
                before=max(0,(k-1)//8-1)
                after=max(0,k//8-1)
                widths={(v+63)//64 for v in (before,after)}
                encoded=r["exports"]-extra
                extra_items=3 if borrow and k==528 else 0
                check(min(widths)*encoded<=r["items"]-extra_items<=max(widths)*encoded,"export stacks")
    return {name:sum(r[name] for r in rows) for name in
            ("made","cycled","checks","products","exports","items","retired")}


def tables(root,driver,borrow=False):
    result=prior.tables(root,driver,policy=lambda job:"C")
    outputs=[]
    for job,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(driver)):
        outputs.append(dict(job=job,**verify(rows,c,job.endswith("C"),borrow,getattr(driver,"CHUNKS",16))))
    return dict(**result,sinks=outputs)


def report(root,out):
    result=tables(root,d,True)
    saved=root/"boundary"
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(set(meta["boundary"])=={j+".dat" for j in d.JOBS} and
          meta["boundary"]==d.lab.manifest(saved),"snapshots")
    cases=[dict(job=j,**row) for j in d.JOBS for row in boundaries((saved/(j+".dat")).read_bytes())]
    write(dict(**result,boundaries=cases),out)


if __name__=="__main__":
    cli(report)
