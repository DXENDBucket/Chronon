"""Explore full periods, scheduled tick stress and electrical production in standalone HTML."""
import csv
import gzip
import json
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/tick.html"
WORK={str(k):name for k,name in enumerate(("预热","连续生产 1","连续生产 2","连续生产 3","连续生产 4","出清与观察"))}
SHIP={k:v.replace("生产","提货") for k,v in WORK.items()}
WAVES={str(k):name+" · "+part for k,(name,part) in enumerate((a,b)
       for a in ("按序预约","交错优先级","侦测器") for b in ("预热","稳定 1","稳定 2"))}
METRICS={"wall":"主循环扣除限速","host":"主机与刻间","tick":"刻内","extra":"刻外余量",
         "engine":"引擎","task_ns":"主线程任务","chunks_ns":"区块模拟","connection_ns":"网络维护"}
QUEUE={"V":"原版堆","W":"有序队列"}


def columns(n,job):
    def read(suffix):
        with gzip.open(ROOT/f"experiments/{n}/runs/{job}{suffix}.csv.gz","rt",encoding="ascii",newline="") as f:
            return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    if n==215:
        for r in read(""):
            yield dict(r,wall=r["work"],count=r["blocks"]+r["fluids"])
    else:
        for r,t in zip(read(""),read("-loop"),strict=True):
            total=t["span"]-t["idle"]-t["yield_ns"]
            yield dict(t,wall=total,host=total-r["engine"],tick=r["wall"],extra=total-r["wall"],
                       count=r["enabled"] if job.endswith("I") else r["sent"])


def experiment(n,labels,phases=SHIP,groups=3,suffix=""):
    rows={}
    metrics={"wall":"刻内含预约","scheduled":"计划刻派发","injection":"负载注入"} if n==215 else METRICS
    unit=" 个回调" if n==215 else " 次供电检查" if suffix=="GI" else " 件交付"
    for group in range(groups):
        for arm in labels:
            job=str(group)+arm
            raw=list(columns(n,job+suffix))
            if len(raw)!=128*len(phases): raise ValueError(job)
            for k,key in enumerate(phases):
                sample=raw[128*k:128*(k+1)]
                def column(name):
                    return [t[name] for t in sample]
                times=column("wall")
                rows[job+"/"+key]=dict(start=128*k+1,times=times,
                    detail={name:column(name) for name in metrics if name!="wall"},
                    count=column("count"),alloc=column("alloc"),mean_us=mean(times)/1000,
                    p99_us=sorted(times)[126]/1000,
                    exceeded=sum(sum(times[i:i+32])>1600000000 for i in range(0,128,32)))
    return dict(phases=phases,arms="".join(labels),labels=labels,groups=groups,rows=rows,unit=unit,metrics=metrics)


def render():
    data={"214":experiment(214,{"B":"空服","N":"一位玩家","O":"连续查仓"}),
          "214x":experiment(214,{"S":"去限速","B":"正常空服","C":"同机主菜单","M":"双人"},groups=1),
          "215":experiment(215,QUEUE,WAVES),
          "218I":experiment(218,QUEUE,WORK,suffix="GI"),
          "218Q":experiment(218,QUEUE,SHIP,suffix="GQ")}
    requests={str(i):[] for i in range(3)}
    with (ROOT/"experiments/214/requests.csv").open(encoding="utf8",newline="") as f:
        for r in csv.DictReader(f):
            if 1<=int(r["request"])<=24:
                requests[r["job"][0]].append([int(r[k]) for k in ("step","stone","inside","ns")])
    data["214"]["receipts"]=requests
    template=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return template.replace("@@ARCHIVE@@",json.dumps(data,ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
