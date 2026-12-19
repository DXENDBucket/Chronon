"""Self-contained explorer for individual server ticks. No Java or host assets."""
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/host.html"
PRESSURE={str(x):f"{x:,} 个观察者" for x in (64,1024,2048,4096,6144,8192)}|{"unknown":"8,192 个，未知写入"}
WORK={str(k):name for k,name in enumerate(("预热与投料","连续生产 1","连续生产 2","连续生产 3","连续生产 4","出清与观察"))}


def experiment(n,prefix,arms):
    path=ROOT/"experiments"/str(n)
    phases=PRESSURE if n==204 else WORK
    rows={}
    for group in range(3):
        for arm in arms:
            job=prefix+str(group+int(n==200))+arm
            with gzip.open(path/"runs"/(job+".csv.gz"),"rt",encoding="ascii",newline="") as f:
                raw=list(csv.DictReader(f))
            for k,key in enumerate(phases,int(n==204)):
                samples=raw[128*k:128*(k+1)]
                if len(samples)!=128 or int(samples[0]["time"])%8:
                    raise ValueError(job)
                def column(name):
                    return [int(t[name]) for t in samples]
                times=column("wall")
                payload=column("view_ns" if n==204 else "topology" if n==206 else "host")
                rows[str(group)+arm+"/"+key]=dict(start=int(samples[0]["step"]),times=times,work=payload,
                    count=column("visits" if n==204 else "probes" if n==206 else "seq"),alloc=column("alloc"),
                    mean_us=mean(times)/1000,p99_us=sorted(times)[math.ceil(.99*128)-1]/1000,
                    exceeded=sum(sum(times[i:i+32])>1600000000 for i in range(0,128,32)))
    return dict(phases=phases,arms=arms,groups=3,rows=rows)


def render():
    data={"206":experiment(206,"1024-","SPO"),"204":experiment(204,"","RJD"),
          "200":experiment(200,"","PS"),"206small":experiment(206,"64-","S"),
          "206medium":experiment(206,"512-","S")}
    template=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return template.replace("@@ARCHIVE@@",json.dumps(data,ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
