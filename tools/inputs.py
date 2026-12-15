"""Experiment 09. Compare one notification per accepted item with one ID batch."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from density import report, RATES, mean_us
from lab import ROOT, BIN, digest

LAB = ROOT/"experiments/09"
JAR = ROOT/"dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar"
PRESS = ROOT/"examples/press-mod/src/main/java/example/press/TimedPress.java"


def trace():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([BIN/"javac","-proc:none","-encoding","UTF-8","-cp",JAR,
                        "-d",tmp,PRESS,LAB/"InputTrace.java"],check=True)
        data=subprocess.check_output([BIN/"java","-cp",os.pathsep.join((tmp,str(JAR))),
                                      "example.press.InputTrace"],text=True)
    print(data,end="")
    return data


def analyze(folder):
    if digest(JAR)!=json.loads((folder/"environment.json").read_text())["library"]:
        raise ValueError("wrong release")
    groups=report(folder,("poll","batch","bitmap"))
    values=[]
    with (folder/"notifications.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(("rate,mode,n,input_us,dispatch_us,total_us,p95_us,max_us,over1ms,over10ms,"
                    "batch_wins,speedup_min,speedup_max,speedup_up,speedup_down").split(","))
        for n in RATES:
            gains=[]
            for pair in range(1,7):
                run=groups[n,"inject",str(pair)]
                gains.append(mean_us(run,"bitmap")/mean_us(run,"batch"))
            wins=sum(g>1 for g in gains)
            rows=groups[n,"inject","all"]
            entry=[n,wins]
            for mode in ("bitmap","batch"):
                times=sorted(int(r[mode+"_ns"])/1000 for r in rows)
                elapsed=statistics.fmean(times)
                inputs=mean_us(rows,mode+"_input")
                metrics=[inputs,elapsed-inputs,elapsed,times[math.ceil(.95*len(times))-1],max(times),
                         sum(t>1000 for t in times),sum(t>10000 for t in times),
                         wins,min(gains),max(gains),statistics.fmean(gains[::2]),statistics.fmean(gains[1::2])]
                w.writerow([n,mode,len(rows),*[round(v,4) for v in metrics]])
                entry.append([round(v,4) for v in metrics[:5]])
            values.append(entry)
    html=PAGE.replace("VALUES_JSON",json.dumps(values,separators=(",",":")))
    (folder.parent/"inputs.html").write_text(html,encoding="utf8",newline="\n")


PAGE="""<!doctype html>
<html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 09 · 投料耗时拆分</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:980px;padding:4vw;color:#18323c;background:#f6f8f7;
font:16px/1.65 system-ui,sans-serif;font-variant-numeric:tabular-nums}
h1{font-size:clamp(23px,4vw,35px);line-height:1.25}small,p{color:#495e69}
select{font:inherit;padding:6px;border-radius:6px;background:white}
nav{display:flex;gap:16px;align-items:center;flex-wrap:wrap}section{background:white;padding:18px;margin:20px 0;border-radius:12px}
article{margin:12px 0}div{height:21px;display:flex;background:#eef1f3}i{background:#0c786c}b{background:#c7642d}
table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{text-align:right;padding:6px 12px;border-bottom:1px solid #dbe4e8}
main{overflow-x:auto}tbody tr:hover,tr.active{background:#dceee8}button{font:inherit;color:#16568d;border:none;background:none;text-decoration:underline;cursor:pointer}
</style>
<small>CHRONON　/　09　·　JAVA 21　·　NEOFORGE 1.21.1</small>
<h1>批量投料节省了哪一段时间？</h1>
<p>十万台逻辑压机，每 32 刻投料一次。每档 36 次峰值，两条路径都用位图调度。所有数字均为投料当刻的机器逻辑耗时，不含其余世界模拟。</p>
<nav><label>同时投料 <select id="rate"></select></label><span style="color:#0c786c">■ 输入与通知</span>
<span style="color:#c7642d">■ 执行与预约</span></nav>
<section id="bars" aria-live="polite"></section>
<main><table><thead><tr><th>台数</th><th>逐个均值 μs</th><th>批量均值 μs</th><th>逐个 P95 μs</th>
<th>批量 P95 μs</th><th>批量更快的组数</th></tr></thead><tbody id="rows"></tbody></table></main>
<p>总时间包括逐件修改库存、收集成功 ID、校验、通知、执行和预约。每组为一个独立服务端进程，按均值比较。图中两条横条共用同一刻度，切换台数后重新缩放。</p>
<script>
const data=VALUES_JSON;
const get=id=>document.getElementById(id);
const choice=get('rate');
choice.innerHTML=data.map(([n])=>'<option>'+n+' 台</option>').join('');
choice.selectedIndex=data.length-1;
function show(){
 const [n,w,s,b]=data[choice.selectedIndex], max=Math.max(s[2],b[2]);
 const parts=[s,b].map(([input,dispatch,total],i)=>
  '<article>'+(i?'批量':'逐个')+' · '+input.toFixed(1)+' + '+dispatch.toFixed(1)+' = '+total.toFixed(1)+
  ' μs<div><i style="width:'+100*input/max+'%"></i><b style="width:'+100*dispatch/max+'%"></b></div></article>');
 get('bars').innerHTML='<strong>'+n+' 台 · 批量在 '+w+'/6 组更快 · 均值加速比 '+(s[2]/b[2]).toFixed(2)+'×</strong>'+parts.join('');
 get('rows').innerHTML=data.map(([count,wins,a,b],i)=>
  '<tr class="'+(count===n?'active':'')+'"><td><button data-i="'+i+'">'+count+'</button></td>'+
  [a[2],b[2],a[3],b[3]].map(x=>'<td>'+x.toFixed(1)+'</td>').join('')+'<td>'+wins+' / 6</td></tr>').join('');
}
get('rows').onclick=e=>{if(e.target.dataset.i!==undefined){choice.selectedIndex=Number(e.target.dataset.i);show();choice.focus();}};
choice.onchange=show;
show();
</script></html>
"""


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--trace",action="store_true")
    args=parser.parse_args()
    if args.trace:
        data=trace()
        expected=LAB/"trace.txt"
        if data!=expected.read_text():
            raise ValueError("trace changed")
    analyze(args.folder)
