"""Render the 24 paired bursts of each kind as a self-contained local report."""
import json
from pathlib import Path
import sys
from library_report import read
from press_report import report


def build(folder):
    report(folder)
    peaks = [[],[],[],[]]
    for fork in range(1,7):
        for r in read(folder/f"pair-{fork}.csv.gz"):
            if r["stage"]!="run" or r["rate"]!="100000" or not int(r["bitmap_calls"]):
                continue
            kind = (2 if r["shuffle"]=="false" else 0) + int(r["inserted"]=="0")
            peaks[kind].append([fork,int(r["offset"]),r["order"],
                                *[int(r[m+"_ns"])/1e6 for m in ("poll","bucket","bitmap")]])
    if any(len(group)!=24 for group in peaks):
        raise ValueError("incomplete peak data")
    html = PAGE.replace("PEAK_ROWS",json.dumps(peaks,separators=(",",":")))
    (folder.parent/"peaks.html").write_text(html,encoding="utf8",newline="\n")


PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 07 · 同步峰值</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1100px;padding:4vw 3vw;color:#192e3b;background:#f6f8f8;
font:16px/1.6 system-ui,sans-serif;font-variant-numeric:tabular-nums}small{color:#3d606b;letter-spacing:.08em}
h1{font-size:clamp(23px,4vw,38px);margin:5px 0}p{color:#445963}header{display:flex;flex-wrap:wrap;gap:1rem}
select{padding:7px 12px;background:white;border:1px solid #a3b6c1;border-radius:6px;font:inherit}
section{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:24px 0}
article{padding:12px;border-top:4px solid var(--c);background:white}b{display:block;font-size:clamp(16px,2vw,25px)}
main{overflow:auto}table{border-collapse:collapse;width:100%;min-width:610px;background:white;font-size:14px}
td,th{border-bottom:1px solid #dbe4e8;text-align:right;padding:6px 10px}
td:nth-child(n+3){width:25%;background:linear-gradient(to right,var(--c) var(--w),transparent var(--w));
background-size:100% 4px;background-repeat:no-repeat;background-position:bottom}
td.hot{font-weight:700;color:#982920}tbody tr:hover{background:#e9f0f4}
@media(max-width:600px){section{gap:5px}article{padding:5px;font-size:12px}}
</style>
<small>CHRONON　/　07　·　NEOFORGE 1.21.1</small>
<h1>十万台逻辑压机的同步峰值</h1>
<p>每组四次高峰，六个独立进程。每行使用相同输入，三列同一刻内轮换计时。数据只覆盖机器更新。</p>
<header><label>场景 <select id="scene"><option>乱序投料</option><option>乱序投料后完工</option>
<option>按序投料</option><option>按序投料后完工</option></select></label>
<label>单次预算 <select id="budget"><option>50 ms</option><option>10 ms</option><option>1 ms</option><option>0.1 ms</option></select></label></header>
<section id="cards" aria-live="polite"></section>
<p id="scale"></p>
<main><table><thead><tr><th>组 / 档内刻</th><th>执行顺序</th><th>逐台 p</th><th>分桶 b</th><th>位图 m</th></tr></thead>
<tbody id="rows"></tbody></table></main>
<p>数字为毫秒。红色粗体代表超预算。执行顺序从左至右。初始注册、预热、空闲刻和校验均未计入。</p>
<script>
const data=PEAK_ROWS;
const el=id=>document.getElementById(id);
const colors=['#6d779e','#cc7135','#008679'];
function render(){
  const set=data[el('scene').selectedIndex], limit=parseFloat(el('budget').value);
  const max=Math.ceil(Math.max(...set.flatMap(r=>r.slice(3))));
  el('scale').textContent='条长共用 0 至 '+max+' ms 刻度。切换场景时重设刻度。';
  el('cards').innerHTML=['逐台','分桶','位图'].map((name,i)=>{
    const times=set.map(r=>r[i+3]),mean=times.reduce((a,b)=>a+b,0)/times.length;
    return '<article style="--c:'+colors[i]+'">'+name+' · 均值<b>'+mean.toFixed(2)+' ms</b>'+
      '超预算 '+times.filter(t=>t>limit).length+' / 24<br>最慢 '+Math.max(...times).toFixed(2)+' ms</article>';
  }).join('');
  el('rows').innerHTML=set.map(([fork,t,order,...times])=>
    '<tr><td>'+fork+' / '+t+'</td><td>'+order+'</td>'+times.map((v,i)=>
    '<td class="'+(v>limit?'hot':'')+'" style="--c:'+colors[i]+';--w:'+(100*v/max)+'%">'+v.toFixed(3)+'</td>'
    ).join('')+'</tr>').join('');
}
el('scene').onchange=el('budget').onchange=render;
render();
</script></html>
"""


if __name__=="__main__":
    build(Path(sys.argv[1]))
