"""Self-contained explorer for individual server ticks. No Java or host assets."""
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import mean
from polling_view import BARRIERS

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/ownership.html"
PRESSURE={str(x):f"{x:,} 个观察者" for x in (64,1024,2048,4096,6144,8192)}|{"unknown":"8,192 个，未知写入"}
WORK={str(k):name for k,name in enumerate(("预热与投料","连续生产 1","连续生产 2","连续生产 3","连续生产 4","出清与观察"))}


def experiment(n,prefix,arms):
    path=ROOT/"experiments"/str(n)
    phases=WORK if n==198 else PRESSURE if n==199 else BARRIERS
    rows={}
    for group in range(3):
        for arm in arms:
            job=prefix+str(group)+arm
            with gzip.open(path/"runs"/(job+".csv.gz"),"rt",encoding="ascii",newline="") as f:
                raw=list(csv.DictReader(f))
            for k,key in enumerate(phases,int(n!=198)):
                samples=raw[128*k:128*(k+1)]
                if len(samples)!=128 or int(samples[0]["time"])%8:
                    raise ValueError(job)
                def column(name):
                    return [int(t[name]) for t in samples]
                times=column("wall")
                payload=column("engine") if n==198 else [sum(int(t[k]) for k in ("clock","world","publish")) for t in samples]
                rows[str(group)+arm+"/"+key]=dict(start=int(samples[0]["step"]),times=times,work=payload,
                    count=column("checks" if n==198 else "reads"),alloc=column("alloc"),
                    mean_us=mean(times)/1000,p99_us=sorted(times)[math.ceil(.99*128)-1]/1000,
                    exceeded=sum(sum(times[i:i+32])>1600000000 for i in range(0,128,32)))
    return dict(phases=phases,arms=arms,groups=3,rows=rows)


def render():
    data={"196P":experiment(196,"P","RN"),"196S":experiment(196,"S","RCN"),
          "192":experiment(192,"","AB"),"198":experiment(198,"","PS"),"199":experiment(199,"","N")}
    template=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return template.replace("@@ARCHIVE@@",json.dumps(data,ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
