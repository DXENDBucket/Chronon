"""Compare the read-visible state at *each* dirty call, including their order."""
import flow83_report as f
import stages88_runs as d
from stages88_runs import lab,check
from cross61_report import old,write,cli
from scale59_report import pressure


def trace(row,late):
    source=row["source"]
    code=0
    if row["ud"]:
        for i in range(2):
            code=code*10000+2000+100*source+10*(late and i==1)
        code=code*10000+1000+100*source+10
    if row["hd"]:
        code=code*10000+1000+100*source+10*row["hopper"]+8
    return code


def verify(rows,job,ref):
    base=lambda data:[{k:v for k,v in r.items() if k not in ("via","trace")} for r in data]
    f.verify(base(rows),"flow83",base(ref))
    result=[]
    for t,row in enumerate(rows):
        via=int(job!="ref88" and t in (0,8,16,48))
        check(row["via"]==via,"dispatch")
        check(row["trace"]==trace(row,job=="late88" and via),f"{job} views at {t}: {row}")
        if row["hd"]:
            result.append(dict(job=job,t=t,via=via,trace=row["trace"],ref=ref[t]["trace"],
                               changed=int(row["trace"]!=ref[t]["trace"]),source=row["source"],
                               hopper=row["hopper"],cool=row["cool"],hs=row["hs"],us=row["us"]))
    return result


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv" for j in d.JOBS])
    check(meta["jobs"]==d.JOBS and meta["flags"]==lab.FLAGS and meta["properties"]==lab.PROPS and
          meta["sources"]==d.sources() and meta["generated"]==d.hashes(),"build")
    data={j:pressure(path/(j+".csv")) for j in d.JOBS}
    results=[t for j in d.JOBS for t in verify(data[j],j,data["ref88"])]
    write(dict(summary=results),out)


if __name__=="__main__":
    cli(report)
