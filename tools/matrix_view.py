"""Offline viewer for the paired scheduler matrix."""
import json


def render(sizes, rates, table):
    return PAGE.replace("__DATA__", json.dumps([sizes, rates, table], separators=(",", ":")))


PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 10 · 调度分界图</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f0;color:#1d3032;font:15px/1.55 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:26px 3vw}h1{font-size:clamp(24px,4vw,36px);margin:3px 0}
small{letter-spacing:.16em;font-weight:700;color:#13685b}p{margin:8px 0 16px}label{display:grid;font-size:13px;gap:4px}
select{background:white;border:1px solid #c1c9c3;padding:8px;border-radius:6px;color:inherit;font-size:15px}
nav{display:flex;flex-wrap:wrap;gap:12px}section{margin-top:18px;background:#fff;padding:16px;border-radius:12px}
.scroll{overflow-x:auto}table{width:100%;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
th,td{padding:5px}#grid{border-spacing:4px;table-layout:fixed;min-width:670px}#grid td{padding:0}
#grid th{text-align:center;font-size:13px}button{font:inherit;font-size:13px;cursor:pointer;display:block;
border:2px solid transparent;border-radius:5px;width:100%;padding:8px 0;color:inherit;background:#e9edeb}
button[aria-pressed=true]{border-color:#193233;box-shadow:0 0 0 1px #193233}
.scan{background:#ffdfb6}.buckets{background:#bedafa}.bitmap{background:#b9d9ce}.event{background:#d9efd2}
h2{font-size:18px;margin:0 0 6px}#detail td,#detail th{border-bottom:1px solid #e9edeb}
#note,#hint,footer{font-size:13px;color:#526468}footer{margin-top:16px}a{color:#126957}
</style>
<main><small>CHRONON &nbsp; / &nbsp; EXPERIMENT 10</small><h1>多少台机器工作时，扫描更快？</h1>
<p>独立 Java 21 回放 · 3 个 JVM · 2,268 组条件 · 逻辑机器耗时，未计入 Minecraft 整服</p>
<nav>
<label>运行状态<select id="phase"><option value="CHANGE">每刻输入</option><option value="TIMER">稳定定时</option>
<option value="BURST">突发当刻</option><option value="IDLE">突发后 7 刻</option><option value="CHURN">每刻重绑末尾 1%</option></select></label>
<label>机器计算<select id="work"><option>递增</option><option selected>简化进度</option><option>24 轮混合</option></select></label>
<label>输入布局<select id="layout"><option>连续</option><option selected>随机</option><option>局部聚集</option></select></label>
<label>格内显示<select id="metric"><option>三组均值筛选</option><option>扫描均值</option><option>分桶均值</option>
<option>位图均值</option><option>扫描 P95</option><option>分桶 P95</option><option>位图 P95</option></select></label>
</nav>
<section><h2>总台数 × 目标活跃比例</h2>
<div id="hint">颜色始终表示均值筛选结论。橙色为扫描，蓝色为分桶，深绿为位图，浅绿为事件路径占优但队列未分胜负。
灰色表示证据不足。单击格子查看实际台数与耗时。</div>
<div class="scroll"><table id="grid"></table></div></section>
<section aria-live="polite"><h2 id="title"></h2><div class="scroll"><table id="detail"></table></div><p id="note"></p></section>
<footer>筛选要求同一路径在三个进程中分别节省至少 10% 且至少 100 ns。目标比例按最近整数台取整，突发空闲期的列表示前一波负载。
CPU 计时精度有限，尤其是短操作。分位数使用块均值。<a href="README.md">实验说明</a> · <a href="mapping.csv">外部 ID 对照数据</a></footer></main>
<script>
const [sizes,rates,data]=__DATA__;
const el=id=>document.getElementById(id);
const labels={scan:"扫描",bitmap:"位图",buckets:"分桶",event:"事件",uncertain:"待定"};
let selectedN=100000, selectedBP=100;
const number=n=>n.toLocaleString("zh-CN");
const time=x=>x>=1e6?(x/1e6).toFixed(2)+" ms":x>=1e3?(x/1e3).toFixed(2)+" μs":x.toFixed(1)+" ns";
function cell(n,bp){
 const state=el("phase").value, idle=state==="IDLE";
 return data[[idle?"BURST":state,el("work").selectedIndex,el("layout").selectedIndex,+idle,n,bp].join(".")];
}
function draw(){
 const metric=el("metric").selectedIndex;
 let grid="<tr><th>台数</th>"+rates.map(r=>"<th>"+r/100+"%</th>").join("")+"</tr>";
 for(const n of sizes){
  grid+="<tr><th>"+number(n)+"</th>";
  for(const bp of rates){
   const [k,win,rows]=cell(n,bp),chosen=n===selectedN&&bp===selectedBP;
   const label=metric===0?labels[win]:time(rows[(metric-1)%3][metric<=3?2:4]);
   grid+='<td><button class="'+win+'" aria-pressed="'+chosen+'" title="目标 '+bp/100+'% · '+number(k)+' 台" onclick="choose('+n+','+bp+',this)">'+label+'</button></td>';
  }
  grid+="</tr>";
 }
 el("grid").innerHTML=grid;
 detail();
}
function choose(n,bp,button){
 selectedN=n;selectedBP=bp;
 document.querySelector('[aria-pressed="true"]').setAttribute("aria-pressed","false");
 button.setAttribute("aria-pressed","true");
 detail();
}
function detail(){
 const [k,win,rows]=cell(selectedN,selectedBP);
 const actual=el("phase").value==="IDLE"?0:k;
 el("title").textContent=number(selectedN)+" 台中实际工作 "+number(actual)+" 台（"+Number((100*actual/selectedN).toFixed(5))+"%） · "+labels[win];
 el("detail").innerHTML="<tr><th>路径</th><th>均值</th><th>P50</th><th>P95</th><th>P99</th><th>超 50 ms</th><th>分配 / 刻</th><th>三组均值范围</th></tr>"+
 rows.map((r,i)=>"<tr><th>"+["扫描","分桶","位图"][i]+"</th>"+r.slice(2,6).map(v=>"<td>"+time(v)+"</td>").join("")+
 "<td>"+(r[6]*100).toFixed(2)+"%</td><td>"+r[8].toFixed(1)+" B</td><td>"+time(Math.min(...r.slice(9)))+" – "+time(Math.max(...r.slice(9)))+"</td></tr>").join("");
 const [blocks,ticks]=rows[0];
 el("note").textContent="每条路径 "+blocks+" 个样本，每样本 "+ticks+" 刻。"+(ticks>1?"超时比例和分位数按块内每刻均值计算，无法还原单刻峰值。":"")+
 (blocks<100?"样本少于 100 个，P99 即最大观察值。":"")+(blocks===6?"百万档每进程只有两个样本，仅供探索。":"");
}
document.querySelectorAll("select").forEach(s=>s.onchange=draw);
draw();
</script></html>
"""
