"""Validate the exact fallback cursor and compare all archived state and event witnesses."""
import hashlib
import view96_runs as d
from off92_report import old,write,cli,check


def read(root,driver):
    path=root/"runs"
    meta=old.manifest(path,[j+".csv.gz" for j in driver.JOBS])
    check(meta["sources"]==driver.sources() and meta["jobs"]==driver.JOBS and
          meta["generated"]==hashlib.sha256(driver.bench().encode()).hexdigest() and
          meta["plans"]=={j:list(map(list,driver.plan(j))) for j in driver.JOBS} and
          meta["flags"]==d.lab.FLAGS and meta["properties"]==d.lab.PROPS,"source")
    return [d.h.host.records(path/(j+".csv.gz")) for j in driver.JOBS]


def verify(host,direct):
    summary=[]
    for j,rows in zip(d.JOBS,(host,direct),strict=True):
        d.validate(rows,j)
    for p,c in zip(host,direct,strict=True):
        k,i=p["step"],p["id"]
        check(p["turns"]==0 and c["turns"]==(2048 if k<16 else 9 if k==16 else 0),"cursor")
        check(c==dict(p,turns=c["turns"]),"trace")
        check(p["live"]==int(k<16) and sum(p[a] for a in ("raw","reserve","pipe","input","output"))==6,"state")
        if k==16:
            check((p["pre"],p["post"],p["held"])==(7,8,0) and
                  p["made"]==1022 and p["before"]==1023,"commit")
            check(p["output"]==int(i not in (0,2)) and p["power"]==1,"dual power")
        if i==0:
            summary.append({key:c[key] for key in
                            ("step","turns","live","before","made","pre","post","held","total","order","checksum")})
    return summary


def report(root,out):
    write(dict(summary=verify(*read(root,d))),out)


if __name__=="__main__":
    cli(report)
