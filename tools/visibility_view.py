"""Render paired server traces with the actual per-tick calls behind each comparison."""
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/visibility.html"
PRESSURE={str(x):f"{x:,} 个观察者" for x in (64,1024,2048,4096,6144,8192)}|{"unknown":"8,192 个，未知写入"}
WORK={str(k):name for k,name in enumerate(("预热","连续生产 1","连续生产 2","连续生产 3","连续生产 4","出清与观察"))}
SHIP={k:v.replace("生产","提货") for k,v in WORK.items()}
SHAPE={"S":"分仓","G":"合仓"}
TIMING={"wall":"完整服务端","host":"宿主"}
BINS=TIMING|{"engine":"引擎","topology":"连通扫描"}
PLAYER=TIMING|{"engine":"引擎","source_ns":"区块源","chunks_ns":"区块模拟","net_ns":"连接维护","drive_ns":"玩家更新"}
B="空服"
C="同机主菜单"


def experiment(n,labels,metrics,keys,unit,phases=WORK,groups=3,suffix=""):
    rows={}
    for group in range(groups):
        for arm in labels:
            job=str(group)+arm+suffix
            path=ROOT/f"experiments/{n}/runs/{job}.csv.gz"
            with gzip.open(path,"rt",encoding="ascii",newline="") as f:
                raw=list(csv.DictReader(f))
            for k,key in enumerate(phases,int(n==211)):
                samples=raw[128*k:128*(k+1)]
                if len(samples)!=128 or int(samples[0]["time"])%8:
                    raise ValueError(job)
                def column(name):
                    return [int(t[name]) for t in samples]
                times=column("wall")
                rows[str(group)+arm+"/"+key]=dict(start=int(samples[0]["step"]),times=times,
                    detail={name:column(name) for name in metrics if name!="wall"},
                    count=[sum(int(t[k]) for k in keys) for t in samples],alloc=column("alloc"),
                    mean_us=mean(times)/1000,p99_us=sorted(times)[math.ceil(.99*128)-1]/1000,
                    exceeded=sum(sum(times[i:i+32])>1600000000 for i in range(0,128,32)))
    return dict(phases=phases,arms="".join(labels),labels=labels,groups=groups,rows=rows,unit=unit,metrics=metrics)


def render():
    data={
        "213":experiment(213,{"S":"去限速","B":B,"C":C,"O":"玩家查仓"},BINS,["sent"]," 件交付",SHIP),
        "207":experiment(207,{"B":B,"N":"近端玩家"},PLAYER,["ticks_n"]," 次区块 Tick"),
        "207other":experiment(207,{"C":C,"F":"远端玩家","A":"玩家操作","M":"两位玩家"},
                              PLAYER,["byte_out","byte_in"]," B 编解码",groups=1),
        "211":experiment(211,{"F":"全量","P":"每页 64 桶","W":"逐桶","D":"可信增量"},
                         TIMING|{"view_ns":"观察段","move_ns":"实物搬运"},["queries"]," 次查询",PRESSURE),
        "212I":experiment(212,SHAPE,BINS,["cells"]," 个非空仓位",suffix="I"),
        "212Q":experiment(212,SHAPE,BINS,["sent"]," 件交付",SHIP,suffix="Q")}
    requests={str(i):[] for i in range(3)}
    with (ROOT/"experiments/213/requests.csv").open(encoding="utf8",newline="") as f:
        for r in csv.DictReader(f):
            if 1<=int(r["request"])<=24:
                requests[r["job"][0]].append([int(r[k]) for k in ("step","stone","inside","ns")])
    data["213"]["receipts"]=requests
    template=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return template.replace("@@ARCHIVE@@",json.dumps(data,ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
