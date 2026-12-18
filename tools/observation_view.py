"""Generate an offline comparison of paired JVMs. The offline verifier also checks the source CSV files."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/observation.html"
SPECS={
    185:("观察者数量",{"R":"逐个读桶","S":"同刻共享"},
         {str(n):f"{n} 个观察者" for n in (0,1,2,4,8,16,32)},
         "原版加速运行。每个观察者逐刻读取 8,192 个真实出货桶并完成自己的阈值计算。只在同一段无写入的观察期间共享。"),
    184:("账本表示",{"P":"稀疏表","D":"连续数组"},
         {"sparse":"间隔 16 投料","full":"全部投料","flip":"交替投料","late":"后段含自动保存","measured":"全部测量段"},
         "原版加速运行。8,192 对真实木桶固定绑定，原版自动保存保留。两种实现都使用逐槽查询。"),
    183:("入口预测",{"R":"逐槽扫描","S":"固定判空","A":"四次历史"},
         {"empty":"全部为空","stride":"间隔 16 投料","full":"全部投料","fixed":"固定一半","flip":"交替一半",
          "random":"随机一半","foreign":"末槽异物","measured":"七段合计"},
         "正常 20 TPS。8,192 对真实木桶，固定、交替、随机三个场景每次都投 4,096 件。"),
    182:("端口规模",{"R":"逐槽扫描","S":"固定判空"},
         {"one":"1 个","sixteen":"16 个","tiny":"256 个","small":"1,024 个","medium":"4,096 个",
          "empty":"8,192 个空入口","cluster":"连续 512 个投料","stride":"每 16 个投一个","full":"全部投料","foreign":"末槽异物"},
         "原版加速运行。配对号中的 L 为百万线单一年龄，H 为一亿线 128 个年龄。")
}


def dataset():
    data={}
    for n,(title,arms,scenes,desc) in SPECS.items():
        with (ROOT/f"experiments/{n}/timing.csv").open(encoding="ascii",newline="") as stream:
            rows=[r for r in csv.DictReader(stream) if r["scene"] in scenes]
        groups=sorted({r["job"][:-1] for r in rows})
        entries={}
        for r in rows:
            k="/".join([r["job"],r["scene"],r["part"]])
            entries[k]={key:float(r.get(key,0)) for key in
                "n mean_us p50_us p95_us p99_us max_us over50 view_us world_us host_us publish_us driver_us alloc_B".split()}
        if len(entries)!=len(arms)*len(scenes)*len(groups)*3: raise ValueError(n)
        data[n]=dict(title=title,arms=arms,scenes=scenes,description=desc,groups=groups,entries=entries)
    return data


def render():
    src=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    return src.replace("@@DATA@@",json.dumps(dataset(),ensure_ascii=False,separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
