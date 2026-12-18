"""Turn three independent round archives into a portable paired-tick explorer."""
import csv
import gzip
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/polling.html"
PHASES={str(f):f"{f} 个观察者" for f in (0,1,2,4,8,16,32)}
BARRIERS={"32":"32 个只读观察者","64":"64 个只读观察者","one":"一对桶往返",
          "cluster":"连续 256 对","stride":"每 16 对选一对","dense":"全部 4,096 对","opaque":"一对桶，写入范围未知"}


def experiment(n):
    path=ROOT/"experiments"/str(n)
    with (path/"timing.csv").open(encoding="ascii",newline="") as f:
        table={(r["job"],r["scene"]):r for r in csv.DictReader(f) if r["part"]=="all"}
    with (path/"capacity.csv").open(encoding="ascii",newline="") as f:
        windows={(r["job"],r["scene"]):int(r["exceeded"]) for r in csv.DictReader(f)}
    phases=BARRIERS if n==189 else PHASES
    arms="RSID" if n==189 else "RS"
    rows={}
    for index in range(4 if n==189 else 3):
        for arm in arms:
            job=str(index)+arm
            with gzip.open(path/"runs"/(job+".csv.gz"),"rt",encoding="ascii",newline="") as f:
                raw=list(csv.DictReader(f))
            for sequence,key in enumerate(phases,1):
                ticks=raw[128*sequence:128*(sequence+1)]
                t=table[job,key]
                if len(ticks)!=128 or sum(int(r["queries"]) for r in ticks)!=int(t["queries"]):
                    raise ValueError((job,key))
                rows[job+"/"+key]=dict(start=int(ticks[0]["step"]),times=[int(r["wall"]) for r in ticks],
                    queries=[int(r["queries"]) for r in ticks],exceeded=windows[job,key],
                    **{k:float(t.get(k,0)) for k in ("mean_us","p99_us","alloc_B","view_us","move_us","over50")})
    return dict(phases=phases,arms=arms,groups=4 if n==189 else 3,rows=rows)


def render():
    data={str(n):experiment(n) for n in (185,186,189)}
    template=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return template.replace("@@ARCHIVE@@",json.dumps(data,ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
