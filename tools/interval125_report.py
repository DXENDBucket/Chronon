"""Independent native checkpoint and event checks for a deferred field representation."""
import interval125_runs as d
from interval125_runs import previous as prev, lab, check
from refill116_report import unpack, state, KEYS
from cross61_report import old, cli, write


def check_clock(r):
    observed=(r["progress"],r["cool"])
    physical=(r["raw_work"],r["raw_cool"])
    if physical==observed:
        check((r["raw_time"]==r["time"])==bool(r["updated"]),"ordinary update")
        return 0
    check(physical==(0,8) and 0<r["progress"]<8 and r["progress"]+r["cool"]==8
          and r["updated"]==1 and r["raw_time"]+r["progress"]==r["time"],"interval")
    return 1


def cold(frame):
    order=sorted((r for r in frame if r["before"]),key=lambda r:r["press"])
    check(all(r["press"]>0 and r["before"]==2*i+1 and r["after"]==2*i+2 and
              r["entering"]==1+int(0<r["pipe"]<r["press"]) and r["leaving"]==r["entering"]-1
              for i,r in enumerate(order)),"cold order")
    check(not any(r["shared"] or r["turns"] or r["fast"] or r["bulk"] for r in frame),"reload must use host")


def equivalent(a,b,reload):
    check(state(a)==state(b) and all(a[k]==b[k] for k in ("updated","time","entering","leaving","seen")),
          "state or listener "+str((a["step"],a["id"])))
    if reload:
        check(bool(a["before"])==bool(b["before"]) and bool(a["after"])==bool(b["after"]),"cold delivery")
    else:
        check(all(a[k]==b[k] for k in ("press","pipe","before","after")),"order")


def challenge(rows,candidate):
    def at(k,i):
        return rows[k*1024+i]
    check(at(16,0)["seen"]==6 and at(16,0)["backing"]==(0 if candidate else 6),"early read")
    check(at(16,512)["input"]==at(16,512)["progress"]==at(17,512)["out"]==0,"cross-station take")
    check(at(16,1)["before"] and not at(16,1)["after"] and at(16,1)["progress"]==8
          and at(17,1)["after"] and at(17,1)["out"]==1,"retry")
    check(all(at(k,6)["progress"]==7 for k in range(16,19)) and at(19,6)["after"],"power")


def report(root,out):
    path=root/"runs"
    saves=[j for j in d.JOBS if not j.startswith("1")]
    files=[j+".csv.gz" for j in d.JOBS]+[f"{j}-{i}.bin" for j in saves for i in prev.SLOTS]
    m=old.manifest(path,files)
    check(m["sources"]==d.sources() and m["jobs"]==d.JOBS and m["flags"]==lab.FLAGS and
          m["plans"]=={j:list(map(list,d.plan(j))) for j in d.JOBS} and m["properties"]==lab.PROPS
          and all(prev.saved.digest_map(m[k],saves) for k in ("regions","copies")),"manifest")
    results=[]
    rows={}
    for j in d.JOBS:
        trace=rows[j]=prev.h.host.records(path/(j+".csv.gz"))
        prev.validate(trace,j)
        resume=j.startswith("1")
        snapshot=unpack(path,d.JOBS[1] if resume else j)
        start=13 if resume else 0
        if j.startswith("2"):
            challenge(trace,j.endswith("C"))
        for k in range(start,41):
            f=trace[(k-start)*1024:(k+1-start)*1024]
            if k==13:
                for r in f:
                    expected=(4,1,1,4,0,4) if j.startswith("2") and r["id"]>=512 else (4,1,1,5,0,3)
                    check(state(r)==state(snapshot[r["id"]])==expected,"checkpoint mismatch")
            if resume and k>=14:
                cold(f)
            if j.endswith("C"):
                left=rows[j[:-1]+"P"][(k-start)*1024:(k+1-start)*1024]
                for a,b in zip(left,f,strict=True):
                    equivalent(a,b,resume)
            stale=sum(check_clock(r) for r in f)
            if j.endswith("P") or resume:
                check(stale==0,"unprojected")
            if j=="0A125C":
                check(stale==1024*int(8<k<40 and k%8!=0),"interval count")
            check(all((r["save_ns"]>0)==(k==13 and not resume) for r in f),"save count")
            results.append(dict(job=j,step=k,stale=stale,shared=f[0]["shared"],expanded=f[0]["expanded"],
                seen=f[0]["seen"],backing=f[0]["backing"],made=sum(bool(r["after"]) for r in f),
                updated=sum(r["updated"] for r in f),first=sum(0<r["pipe"]<r["press"] for r in f),
                **{key:sum(r[key] for r in f) for key in KEYS}))
    write(dict(summary=results),out)


if __name__=="__main__":
    cli(report)
