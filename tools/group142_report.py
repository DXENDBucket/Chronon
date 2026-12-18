"""Measure repeated delivery and include lease acquisition and final materialization separately."""
import json
import group142_runs as d
from borrow141_report import tables,cli,write,check


def pairs(result):
    runs={(row["job"],row["part"]):row for row in result["parts"]}
    delta=[]
    for (j,part),candidate in runs.items():
        if not j.endswith("C"): continue
        reference=runs[j[:-1]+"P",part]
        check((candidate["ticks"],candidate["made"])==(reference["ticks"],reference["made"]),"load")
        delta.append(dict(job=j,part=part,**{k:round(reference[k]-candidate[k],3) for k in
                        ("mean_us","p50_us","p95_us","p99_us","blocks_us","alloc_B","over50","cpu_us")}))
    return delta


def full(root,result):
    records=json.loads((root/"runs/manifest.json").read_text())["extra"]
    for r in result["lifecycle"]:
        a,b=records[r["job"]]["costs"]
        check(a[:1]==["CERT60"] and b[:1]==["RELEASE60"] and min(a[2],b[2])>0,"costs")
        yield dict(job=r["job"],cert_ms=a[2]/1e6,release_ms=b[2]/1e6,
                   total_per_tick_us=round(r["mean_us"]+(a[2]+b[2])/(1000*r["ticks"]),3))


def data(root,driver):
    result=tables(root,driver)
    return dict(**result,pairs=pairs(result),charged=list(full(root,result)))


def report(root,out):
    write(data(root,d),out)


if __name__=="__main__":
    cli(report)
