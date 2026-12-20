"""Identify actual dependencies before a centre is sent, with no extra server callbacks."""
from collections import defaultdict
import lane269_report as lane
import door281_runs as d
from ground277_report import old,proofs,extras,check,cli,prior
from contact280_report import account,cases


def doors(events,j,tables):
    visits=[r for r in tables["visit"] if r["job"]==j and r["cycle"]==1]
    for v in visits:
        x=v["x"]
        base=next(r["ns"] for r in events if r["event"]=="order" and r["x"]==x)
        end=base+v["send"]
        def allof(name):
            return [r for r in events if r["event"]==name and r["x"]==x and base<=r["ns"]<=end]
        def one(name):
            item,=allof(name)
            return item
        prep,post,sync,ready,marked=map(one,("prepare","post","syncGate","sendable","marked"))
        ring=allof("ring")
        check(len(ring)==9 and {(a["a"],a["b"]) for a in ring}==
              {(x+i,z) for i in range(-1,2) for z in range(-1,2)},"missing neighbor")
        centre,=[a for a in ring if a["a"]==x and a["b"]==0]
        last=max(ring,key=lambda a:a["ns"])
        check(centre["ns"]<=base+v["publication"] and prep["ns"]<=post["ns"] and
              last["ns"]<=post["ns"]<=sync["ns"]<=ready["ns"]<=marked["ns"]<=end,"readiness order")
        sender=marked["b"]
        passes=[r for r in events if r["event"]=="batchDoor" and r["a"]==sender and
                marked["ns"]<=r["ns"]<=end]
        check(sender>0 and passes and all(r["c"] for r in (post,sync,ready,marked)),"send gate")
        blocked=sum((r["b"]>>32)>=(r["b"]&0xffffffff) for r in passes)
        check((passes[-1]["b"]>>32)<(passes[-1]["b"]&0xffffffff),"last batch")
        a=base+v["publication"]
        b=max(a,last["ns"])
        check(b<=post["ns"],"post before centre")
        row=dict(job=j,x=x,prepare=prep["ns"]-base,full=v["publication"],
                 ring_dx=last["a"]-x,ring_z=last["b"],post=post["ns"]-base,
                 gate=sync["a"],sender=sender,passes=len(passes),ack_blocked=blocked,send=v["send"])
        stamps=[a,b,post["ns"],sync["ns"],ready["ns"],marked["ns"],passes[0]["ns"],end]
        parts="neighbours scheduling postprocess sync mark next_pass selection".split()
        split={k:r-l for k,l,r in zip(parts,stamps,stamps[1:])}
        check(sum(split.values())==v["send"]-v["publication"] and min(split.values())>=0,"send partition")
        tables["door"].append(row|split)


def audit(tables,j,path,result):
    old.audit(tables,j,path,result,expected_inline=False)
    proofs(tables,j,path,enabled=False,monitor=False)
    side=defaultdict(list)
    for name in ("visit","summary","timing","after"):side[name]=tables[name]
    lane.audit(side,j,path,result)
    for k,items in side.items():
        if k not in ("visit","summary","timing","after","trial","gaps","unvisited"):tables[k].extend(items)
    doors(lane.prev.parse(path/f"{j}-visit.csv.gz"),j,tables)


def report(root,out):
    jobs=d.JOBS
    files=[*extras(jobs),*(f"{j}-{key}.csv.gz" for j in jobs for key in d.LOG)]
    old.prev.report(root,out,d,lambda _:[],files,audit)
    tables=defaultdict(list)
    prior.contrasts(tables,281,{j:root/"runs" for j in jobs},[])
    account(tables,list(cases(out)),"probe",lambda r:0)
    old.prev.write(tables,out)
    old.vertical(root,out,jobs)


if __name__=="__main__":cli(report)
