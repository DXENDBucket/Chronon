"""Inspect one real native phase or one measured NeoForge request at a time, fully offline."""
import argparse
import json
from pathlib import Path

import fleet173_report as live
import checkpoint174_report as io

ROOT=Path(__file__).resolve().parents[1]


def dataset():
    native=[]
    for j in live.d.JOBS:
        sample=live.active(live.read(live.d.EXP/f"runs/{j}.csv.gz"))
        if not native:
            native=[[r["total"],r["made"],r["exceptions"],[]] for r in sample]
        for row,r in zip(native,sample):
            if row[:3]!=[r["total"],r["made"],r["exceptions"]]:
                raise ValueError("phase mismatch")
            row[-1].append(round(r["wall"]/1000,1))
    stock=[live.ref.stock(k) for k in range(1034)]
    disks={}
    for n in io.d.COUNTS:
        trial=io.d.Trial(n)
        for j in trial.JOBS:
            home=io.d.EXP/str(n)
            rows=io.d.prev.prior.batch.h.host.records(home/f"runs/{j}-ticks.csv.gz")
            stop=rows[-1]["fence_begin"]
            req=io.read(home/f"requests/{j}.csv.gz")
            frames=[[r["step"],r["x"],r["z"],r["bytes"],
                *(round((r[k]-stop)/1e6,4) for k in ("issue","enter","file","written","done"))]
                for r in req if r["kind"]==3]
            if len(frames)!=n: raise ValueError(j)
            disks[j]=[n*64*76,round(rows[-1]["fence_ns"]/1e6,4),frames]
    return [native,stock,disks]


def render():
    return HTML.replace("@DATA@",json.dumps(dataset(),separators=(",",":"))).encode()


HTML="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chronon · 两种时钟</title>
<style>
*{box-sizing:border-box}body{background:#111214;color:#f6f5f1;margin:0;font:16px/1.65 system-ui,sans-serif}
main{max-width:1080px;margin:auto;padding:4vw}header{display:flex;align-items:center;gap:18px}
h1{font-size:clamp(24px,5vw,45px);margin:0}h2{font-weight:600;margin:0;font-size:22px}
section{margin:26px 0;padding:24px;border:1px solid #48494b;background:#191a1d}
p,small,.soft{color:#c1c4c8}strong,b{font-variant-numeric:tabular-nums}a{color:#b9f1df}
small{letter-spacing:.1em}input{width:100%;accent-color:#b9f1df;margin:18px 0;cursor:pointer}
button,select{color:inherit;background:#242629;border:1px solid #777;padding:7px 12px;font-size:14px}
button:hover{background:white;color:black}button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #ffc980}
.row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px}
.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin:16px 0}
.grid div{border-top:1px solid #666;padding-top:8px}.grid b{font-size:clamp(18px,3vw,30px);display:block}
table{width:100%;text-align:right;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{padding:7px 4px;border-bottom:1px solid #444}td:first-child,th:first-child{text-align:left}
.scroll{overflow:auto}tr:first-child td{color:#b9f1df}
#chart{width:100%;background:#0f1013;display:block;margin:12px 0}
.swatch{padding-left:9px;border-left:6px solid var(--c);margin-right:16px;white-space:nowrap}
#chosen{font-variant-numeric:tabular-nums;min-height:52px}
@media(max-width:570px){section{padding:13px}.grid{grid-template-columns:1fr 1fr}.grid div:last-child{grid-column:1/-1}table{font-size:13px}}
</style>
<main>
<header><svg width="46" height="62" viewBox="0 0 46 62" aria-hidden="true" fill="none" stroke="white" stroke-width="3">
<path d="M1 3H45M1 59H45M6 4Q5 20 23 31Q41 43 40 58H6Q6 42 23 31Q41 19 40 4Z"/>
<path fill="white" stroke="none" d="M12 13H34L23 26ZM10 55L23 45L36 55Z"/></svg>
<div><small>CHRONON / BEYOND LABORATORY</small><h1>两种时钟</h1></div></header>
<section>
<small>173 · 独立服 / 原生双栈配方</small><h2>暂停一条线，其余 311,295 条照常走</h2>
<p>拖动到任意一个已执行的游戏刻。前 128 刻只暂停 155648 号。表中是该刻结束后的每线数量，横向相加应始终为 128。</p>
<div class="row"><strong id="phase"></strong><div>
<button data-age="17">首件</button> <button data-age="129">解除</button>
<button data-age="513">补料</button> <button data-age="1033">主批结束</button> <button data-age="1161">末件</button></div></div>
<input id="age" type="range" min="1" max="1161" value="1033" aria-label="活动刻">
<div class="grid"><div>累计成品<b id="total"></b></div><div>本刻成品<b id="delta"></b></div><div>不同步的线<b id="exceptions"></b></div></div>
<div class="scroll"><table><thead><tr><th>观察对象</th><th>年龄</th><th>储备</th><th>上游</th><th>漏斗</th><th>压机</th><th>成品</th></tr></thead><tbody id="lines"></tbody></table></div>
<p id="timings"></p><a href="../experiments/173/README.md">查看三对逐刻测量</a>
</section>
<section>
<small>174 · NeoForge / 逐台事件与真实区块</small><h2>最后一刻到达时，写入走到了哪一步</h2>
<p>每行表示一个固定请求。以末刻开始等待为零点，负数表示此前已经发生。拖动下方滑块逐笔查看。仅比较同一实验内的路径。</p>
<div class="row"><select id="job" aria-label="选择服务端"></select><strong id="fence"></strong></div>
<p><span class="swatch" style="--c:#74839b">进入后台前</span><span class="swatch" style="--c:#b9f1df">区域记录准备</span><span class="swatch" style="--c:#ffc980">区域文件写入</span><span class="swatch" style="--c:#ee91a4">返回至回调</span></p>
<svg id="chart" role="img" aria-label="目标区块写入时间轴"></svg>
<div class="row soft"><span id="low"></span><span>白色竖线为等待起点</span><span id="high"></span></div>
<input id="req" type="range" min="1" value="56" max="56" aria-label="写入序号">
<div id="chosen"></div>
<p>准备段包括 NBT 写出、压缩等工作。回调完成无法证明设备持久化。图中只展示收尾的固定请求，前置整批保存与等待也计入报告。</p>
<a href="../experiments/174/README.md">查看保存控制和完整成本</a>
</section></main>
<script>
const [ticks,counts,jobs]=@DATA@;
const get=id=>document.getElementById(id), fmt=x=>x.toLocaleString('en-US'), show=(id,s)=>get(id).textContent=s;
function state(){
 const t=Number(get('age').value),[total,made,e,ms]=ticks[t-1];
 show('phase','第 '+t+' / 1,161 刻');show('total',fmt(total));show('delta',fmt(made));show('exceptions',e);
 get('lines').innerHTML=[['公共状态',Math.min(t,1033)],['155648 号',Math.max(t-128,0)]].map(([name,i])=>
 '<tr><td>'+name+'</td><td>'+[i,...counts[i]].join('</td><td>')+'</td></tr>').join('');
 show('timings','该刻完整服务端耗时，μs。逐线加校验 '+[ms[0],ms[3],ms[4]].join(' / ')+'，共享 '+[ms[1],ms[2],ms[5]].join(' / ')+'。');
}
get('age').oninput=state;
document.querySelectorAll('[data-age]').forEach(b=>b.onclick=()=>{get('age').value=b.dataset.age;state()});
const job=get('job'),req=get('req');
for(const [key,[size]] of Object.entries(jobs))job.add(new Option(fmt(size)+' · '+(key.endsWith('C')?'有序排空':'逐台退出')+' · '+key,key));
function plot(){
 const [n,wait,rows]=jobs[job.value],i=Number(req.value)-1;
 const lo=Math.min(0,...rows.map(a=>a[4])),hi=Math.max(wait,...rows.map(a=>a[8]));
 const x=t=>8+984*(t-lo)/(hi-lo),height=rows.length*6+8;
 const colors=['#74839b','#b9f1df','#ffc980','#ee91a4'];
 let bars='<rect width="1000" y="'+(i*6+3)+'" height="6" fill="#55565a"/>';
 rows.forEach((a,k)=>colors.forEach((c,j)=>{
   const start=x(a[j+4]),w=x(a[j+5])-start;
   bars+='<rect x="'+start+'" y="'+(4+6*k)+'" width="'+w+'" height="4" fill="'+c+'"/>';
 }));
 get('chart').setAttribute('viewBox','0 0 1000 '+height);
 get('chart').innerHTML=bars+'<line x1="'+x(0)+'" x2="'+x(0)+'" y1="0" y2="'+height+'" stroke="white" stroke-width="2"/>';
 show('low',lo.toFixed(2)+' ms');show('high',hi.toFixed(2)+' ms');show('fence','末刻等待 '+wait.toFixed(3)+' ms');
 const [k,cx,cz,bytes,a,b,c,d,end]=rows[i];
 show('chosen','第 '+(i+1)+' 笔 · k'+k+' · 区块 ('+cx+', '+cz+') · '+fmt(bytes)+' B。提交 '+a.toFixed(3)+' ms，进入后台存储 '+b.toFixed(3)+' ms，区域写入 '+c.toFixed(3)+' 至 '+d.toFixed(3)+' ms，完成回调 '+end.toFixed(3)+' ms。');
}
job.onchange=()=>{req.max=jobs[job.value][2].length;req.value=req.max;plot()};
req.oninput=plot;job.selectedIndex=1;job.onchange();state();
</script></html>
"""


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.parse_args().output.write_bytes(render())
