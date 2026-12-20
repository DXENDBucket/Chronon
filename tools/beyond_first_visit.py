"""Rebuild the paired arrivals, ownership of the stall and world-time gameplay regression."""
import argparse
import csv
from pathlib import Path
import tempfile
from beyond_objects import ROOT,verify

REPORTS=("visit255","scout256","fixed257","barrier258","repeat259","inside260")


def rows(n,key):
    with (ROOT/f"experiments/{n}/{key}.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def check(value,msg):
    if not value:raise ValueError(msg)


def summary():
    n=0
    for k,count in ((255,3),(256,7),(258,1),(260,1)):
        stock=rows(k,"stock")[1:]
        jobs={r["job"] for r in stock}
        total=[t for t in rows(k,"timing") if (t["scope"],t["scene"],t["part"])==("loop","all","all")]
        check(len(total)==len(jobs)==len(stock)==count and {r["job"] for r in total}==jobs,"server count")
        check(all((r["physical"],r["native"])==("40960","0") for r in stock),"inventory")
        check(all((r["n"],r["checks"],r["sent"])==("768","98304","40960") for r in total),"operation count")
        visits=rows(k,"visit")
        check(len(visits)==count*14 and len(rows(k,"after"))==count,"visit and recovery sample")
        n+=count
    print(n,"servers,",768*n,"measured intervals and",768*n,"online recovery ticks")
    a={v["job"]:v for v in rows(256,"trial")}
    for j in range(3):
        b,p=[a[str(j)+k+"M"] for k in "BP"]
        def delta(key):return round((float(p[key])-float(b[key]))/1000,3)
        print(j,"forecast minus control, ms",*[delta(k) for k in ("mean_us","p95_us","p99_us")],
              "joint visits",b["both"],p["both"])
    print("abandoned forecast")
    for r in rows(256,"unvisited"):
        if r["job"]=="0WM":print(r["x"],r["status"],r["records"],"records")
    history=rows(257,"timeline")
    check(len(history)==10 and len(rows(257,"cold"))==1,"observer and cold controls")
    for r in history:print(r["job"],r["preview"],r["w16"],r["receipt"])
    for row in rows(259,"comparison"):
        check(row["receipt"]=="280 280 280","late payment")
        print(row["arm"],row["w16"],row["receipt"])
    for k in (257,259):
        pre=[r for r in rows(k,"observed") if r["job"]=="lease_burst" and int(r["tick"])<236]
        check(len(pre)==5 and all(r["now"]=="WAIT" and r["state"]=="CHUNK" for r in pre),"early visibility")
    samples=rows(260,"inside")
    long=[v for v in samples if int(v["elapsed"])>100_000_000]
    check(len(long)==5 and all(r["blending"]==r["samples"] and int(r["samples"])>0 for r in long)
          and sum(int(v["blending"]) for v in long)==208,"worker classification")
    print(sum(int(v["samples"]) for v in samples),"worker samples from",len(samples),"turns")
    print("longest synchronous request",max(rows(258,"cause"),key=lambda v:int(v["get_ns"])))


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    folder=ROOT/".local"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        verify(Path(tmp),REPORTS,255,{})
    summary()
