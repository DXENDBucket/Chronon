"""Regenerate the portable density comparison from validated six-fork measurements."""
import csv
import json
from pathlib import Path
import sys
from density import report, RATES, MODES


def render(folder):
    report(folder)
    data={}
    for r in csv.DictReader((folder/"summary.csv").open()):
        if r["phase"]=="setup" or r["phase"]=="idle" or r["pair"]!="all":
            continue
        data[f'{r["phase"]}-{r["rate"]}-{r["mode"]}']=[float(r[k]) for k in ("mean_us","p95_us","max_us")]
    with (folder/"comparisons.csv").open() as f:
        for r in csv.DictReader(f):
            if r["phase"]!="idle":
                data[f'{r["phase"]}-{r["rate"]}-{r["mode"]}'].append(int(r["poll_wins"]))
    page=PAGE.replace("DATA_JSON",json.dumps(data,separators=(",",":")))
    page=page.replace("RATE_JSON",json.dumps(RATES)).replace("MODE_JSON",json.dumps(MODES))
    (folder.parent/"density.html").write_text(page,encoding="utf8",newline="\n")


PAGE="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 08 · 唤醒密度</title>
<style>
body{margin:auto;max-width:1010px;padding:3vw 4vw 6vw;color:#142e38;background:#f6f8f7;font:16px/1.55 system-ui,sans-serif;font-variant-numeric:tabular-nums}
h1{font-size:clamp(23px,4vw,36px);margin:8px 0}small{letter-spacing:.12em}p,small{color:#475d68}
select{font:inherit;border:1px solid #a8b7bd;border-radius:6px;padding:7px;background:white}
header,nav{display:flex;flex-wrap:wrap;gap:18px;align-items:center;margin:18px 0}nav{font-weight:650}
svg,table{background:white;border-radius:10px;width:100%}svg{min-width:680px}section{overflow-x:auto}
table{border-collapse:collapse;text-align:right;min-width:620px}td,th{padding:7px 13px;border-bottom:1px solid #e1e8e8}
th{background:#dfeae9}tr:hover,td.best{background:#e3f3e9}td.best{font-weight:700}
</style>
<small>CHRONON　/　08　·　NEOFORGE 1.21.1</small>
<h1>同时唤醒多少台机器，扫描开始占优？</h1>
<p>固定十万台逻辑压机，每 32 刻投料一次。每次启动使用同一随机排列。只计机器更新，未包含世界其他工作。</p>
<header><label>观察窗口 <select id="stage"><option value="inject">投料当刻</option><option value="finish">完工当刻</option><option value="cycle">全周期的每刻</option></select></label>
<label>比较指标 <select id="metric"><option>平均</option><option>P95</option><option>最大</option></select></label></header>
<nav><span style="color:#4557b2">● 逐台</span><span style="color:#b54f14">● 分桶</span><span style="color:#007564">● 位图</span><span id="samples"></span></nav>
<section><svg viewBox="0 0 940 370" id="plot" role="img" aria-label="唤醒密度与更新耗时的双对数折线图"></svg></section>
<p>横轴为投料比例，纵轴为微秒。两轴均采用对数刻度。曲线仅连接实测点，越低越快。全周期包含 30 个空闲刻，P95 可能掩盖投料尖峰。</p>
<section><table><thead><tr><th>投料比例</th><th>机器数</th><th>逐台 μs</th><th>分桶 μs</th><th>位图 μs</th><th>逐台快于位图</th></tr></thead><tbody id="rows"></tbody></table></section>
<p>绿色标出当前指标下的最小值。末列固定比较各独立进程的均值，显示逐台快于位图的进程数。接近时应参考多组波动。</p>
<script>
const data=DATA_JSON, rates=RATE_JSON, modes=MODE_JSON;
const names=['逐台','分桶','位图'], colors=['#4557b2','#b54f14','#007564'];
const el=id=>document.getElementById(id);
function render(){
 const stage=el('stage').value,k=el('metric').selectedIndex;
 const stat=(n,i)=>data[stage+'-'+n+'-'+modes[i]];
 const value=(n,i)=>stat(n,i)[k];
 const x=n=>85+Math.log10(n/100)*270;
 const y=v=>318-48*Math.log10(v);
 let svg='<g font-family="system-ui" font-size="14" fill="#405461">';
 for(const us of [1,10,100,1000,10000,100000]){
   svg+='<path stroke="#dee6ea" d="M85 '+y(us)+'H895"/><text text-anchor="end" x="74" y="'+(y(us)+5)+'">'+us+'</text>';
 }
 for(const n of [100,250,500,1000,2000,4000,10000,25000,50000,100000]){
   svg+='<text x="'+x(n)+'" y="346" text-anchor="middle">'+n/1000+'%</text>';
 }
 modes.forEach((_,i)=>{
   const points=rates.map(n=>x(n)+','+y(value(n,i))).join(' ');
   svg+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="2.6" points="'+points+'"/>';
   for(const n of rates)svg+='<circle fill="'+colors[i]+'" cx="'+x(n)+'" cy="'+y(value(n,i))+'" r="4"><title>'+names[i]+' · '+n+' 台 · '+value(n,i).toFixed(2)+' μs</title></circle>';
 });
 el('plot').innerHTML=svg+'</g>';
 el('samples').textContent=stage==='cycle'?'每档 1,152 刻':'每档 36 刻';
 el('rows').innerHTML=rates.map(n=>{
   const vals=modes.map((_,i)=>value(n,i));
   return '<tr><td>'+n/1000+'%</td><td>'+n+'</td>'+vals.map(v=>
     '<td class="'+(v===Math.min(...vals)?'best':'')+'">'+v.toFixed(2)+'</td>').join('')+'<td>'+stat(n,2)[3]+' / 6</td></tr>';
 }).join('');
}
el('stage').onchange=el('metric').onchange=render;
render();
</script></html>
"""


if __name__=="__main__":
    render(Path(sys.argv[1]))
