"""Generate a self-contained 32-tick inspector. Read only archived trial data."""
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/progress.html"


def records(stream):
    return [{k:int(v) for k,v in r.items() if k!="job"} for r in csv.DictReader(stream)]


def group(root,stem):
    with (root/(stem+".csv")).open(encoding="ascii") as f:
        table=defaultdict(list)
        for v in csv.DictReader(f):
            if 1<=int(v["step"])<=1536:table[v["job"]].append(v)
        return table


def dataset():
    data={}
    for n in (246,247):
        root=ROOT/"experiments"/str(n)
        detailed=n==246
        if detailed:full=group(root,"service")
        for pair in ("0RM","1RM","2RM","0HM"):
            for arm in "AB":
                j=pair[0]+arm+pair[1:]
                def read(s):
                    with gzip.open(root/"runs"/(j+"-"+s+".csv.gz"),"rt",encoding="ascii") as f:
                        return records(f)
                def split(v):return [v[i:i+32] for i in range(0,len(v),32)]
                rows=[]
                for w in split(read("loop")):
                    ns=[v["span"]-v["idle"]-v["yield_ns"] for v in w]
                    rows.append([round(sum(ns)/32e6,3),round(sum(v["unload_ns"] for v in w)/32e6,3),
                        round(max(ns)/1e6,3),sum(t>50000000 for t in ns),round(sum(v["alloc"] for v in w)/32e6,3)])
                assert len(rows)==24
                if detailed:
                    rows.extend([[None]*5 for _ in range(24)])
                    for v,svc,hist,attempts in zip(rows,split(full[j]),split(read("handoff")),split(read("retry234")),strict=True):
                        v.extend([int(svc[-1]["before"]),sum(int(q["wrapped"]) for q in svc),
                            sum(q["generation"]+q["sync"] for q in attempts),
                            sum(q["joined"]+q["miss"] for q in hist) if arm=="A" else 0,
                            round(sum(q["spin_ns"] for q in hist)/1e6,4)])
                data[str(n)+pair+arm]=rows
    return data


def render():
    return TEMPLATE.replace("@DATA@",json.dumps(dataset(),separators=(",",":"))).encode("utf8")


TEMPLATE="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon · 交接与尾债</title>
<style>
:root{--ink:#15262a;--muted:#506566;--sea:#00776b;--rust:#b04526;--rule:#ced8d0}
*{box-sizing:border-box}body{margin:0;color:var(--ink);background:#f5f6f0;font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}
main{margin:auto;max-width:1080px;padding:36px 4vw 60px}header{border-top:4px solid;padding-top:16px}
h1{font-size:clamp(26px,4vw,42px);margin:8px 0 0;letter-spacing:-.03em}
small,.caption{color:var(--muted);font-size:14px}label{display:flex;gap:6px;align-items:center}
nav,section{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
select,button{font:inherit;color:inherit;border:1px solid #9aaea6;padding:5px 9px;background:white;border-radius:4px}
button{cursor:pointer}select:focus,button:focus,input:focus{outline:2px solid var(--sea)}
figure{background:white;margin:18px 0 14px;border:1px solid var(--rule);padding:16px;border-radius:6px}
svg{width:100%;display:block;cursor:crosshair}svg text{font-size:15px;fill:var(--muted)}
input{min-width:70px;flex:1;accent-color:var(--sea)}strong{font-weight:650}
.b{color:var(--rust)}.a{color:var(--sea)}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td,th{padding:6px 10px;text-align:right;border-bottom:1px solid var(--rule)}th:first-child{text-align:left}
h2{font-size:20px;margin:18px 0 4px}.note{margin-top:18px;color:var(--muted)}a{color:var(--sea)}
@media(max-width:650px){main{padding:18px 12px}figure{padding:8px}svg text{font-size:22px}td,th{padding:6px 3px;font-size:13px}label{font-size:14px}}
</style><main>
<header><small>CHRONON　/　BEYOND PROGRESS　/　Minecraft Java 1.21.1</small>
<h1>为什么不再短等了，卸载却更快了？</h1>
<p>先选八地，沿时间线回到传送较慢的阶段。第 246 轮的三台干预服在第 641 至 768 刻都没有进入短等。进入这一档前，主线程通道已排空。</p></header>
<nav><label>记录<select id="round"><option value="246">246 · 有内部诊断</option><option value="247">247 · 关内部诊断</option></select></label>
<label>配对<select id="pair"><option value="0RM">八地 1</option><option value="1RM">八地 2</option><option value="2RM">八地 3</option><option value="0HM">两地</option></select></label>
<label>纵轴<select id="metric"></select></label></nav>
<figure>
<section><strong class="b">● B 对照</strong><strong class="a">◆ A 允许短等</strong><span class="caption" id="unit"></span></section>
<svg id="graph" viewBox="0 0 960 284" role="img" aria-label="每 32 刻选定指标的变化"></svg>
<section><button id="prev" aria-label="前一窗口">←</button><input type="range" id="at" min="0" max="47" value="20" aria-label="选择 32 刻窗口"><button id="next" aria-label="后一窗口">→</button></section>
<div class="caption">点击图表或使用方向键。横轴为刻号，灰底为停止传送后的在线观察。白色区域每四窗换一档。</div>
</figure>
<h2 id="window" aria-live="polite"></h2>
<table><thead><tr><th>同一输入位置</th><th class="b">B</th><th class="a">A</th><th>A − B</th></tr></thead><tbody id="values"></tbody></table>
<p class="note" id="detail"></p>
<p>每窗 32 刻。只扣主动限速，完整间隔含刻间服务与真实等待。末窗值和峰值各有口径。未包装从 FULL 提交计到进入包装，包含邮箱、登记、重排和选择。没有计时的恢复段留空。两臂按输入刻对齐，异步到达与原版世界历史可不同，不能把每个差值解读成节省的 CPU。</p>
<a href="../experiments/246/README.md">246 · 含探针的解释</a>　<a href="../experiments/247/README.md">247 · 独立复测</a>　<a href="stage-244-249.md">阶段报告</a>
</main><script>
const data=@DATA@;
const by=id=>document.getElementById(id), round=by("round"), pair=by("pair"), metric=by("metric"), at=by("at"), graph=by("graph");
const names=["完整间隔均值 ms","卸载段均值 ms","完整间隔最大值 ms","超过 50 ms 的刻数","主线程分配 MB/刻",
"窗末未包装 FULL","本窗进入包装 FULL","本窗失败重排","本窗实际短等次数","本窗短等总计 ms"];
const labels=["空闲","每 16 刻","每 8 刻","每 4 刻","每 2 刻","每刻","停发在线"];
const fmt=v=>v===null?"—":v.toLocaleString("zh-CN",{maximumFractionDigits:4});
function setup(){
 const n=round.value==="246"?10:5,old=Number(metric.value);
 metric.innerHTML=names.slice(0,n).map((v,i)=>'<option value="'+i+'">'+v+'</option>').join("");
 metric.value=old>=n?0:old; draw()
}
function draw(){
 const id=round.value+pair.value,a=data[id+"A"],b=data[id+"B"],m=+metric.value, n=a.length;
 at.max=n-1; const i=Math.min(+at.value,n-1), phase=Math.min(6,Math.floor(i/4));
 const vals=[...a,...b].map(r=>r[m]),top=Math.max(1,...vals),dx=850/n,x=t=>90+t*dx,y=v=>235-200*v/top;
 let svg=n>24?'<rect x="'+x(24)+'" y="16" width="425" height="220" fill="#eff2ef"/>':"";
 svg+='<rect x="'+x(i)+'" y="16" width="'+dx+'" height="220" fill="#f8e4b8"/>';
 for(let j=0;j<=4;j++){
   const z=j*top/4;
   svg+='<path d="M90 '+y(z)+'h850" stroke="#d9e0dc"/><text x="84" y="'+(y(z)+5)+'" text-anchor="end">'+fmt(+z.toFixed(2))+'</text>'
 }
 for(let j=0;j<=n;j+=4){
   svg+='<path d="M'+x(j)+' 16v220" stroke="#c8d5ce" stroke-dasharray="4 4"/>';
   if(j%8===0||n===24)svg+='<text x="'+x(j)+'" y="269" text-anchor="middle">'+(j*32)+'</text>'
 }
 for(const [r,c] of [[b,"#b04526"],[a,"#00776b"]]){
   const pts=r.map((v,k)=>[x(k+.5),y(v[m])]).slice(0,m<5?24:n);
   svg+='<polyline fill="none" stroke="'+c+'" stroke-width="2.6" points="'+pts.join(" ")+'"/>';
   for(const [u,v] of pts)svg+=(r===a?'<path d="M'+u+' '+v+'m-5 0 5 -5 5 5 -5 5z"':'<circle cx="'+u+'" cy="'+v+'" r="4"')+' fill="'+c+'"/>'
 }
 graph.innerHTML=svg; by("unit").textContent=names[m];
 by("window").textContent="第 "+(i*32+1)+" 至 "+(i*32+32)+" 刻　·　"+labels[phase]+(phase>0&&phase<6?"传送一次":"");
 by("values").innerHTML=names.slice(0,a[i].length).map((label,k)=>{
   const v=a[i][k],u=b[i][k];return '<tr><th>'+label+'</th><td>'+fmt(u)+'</td><td>'+fmt(v)+'</td><td>'+fmt(v===null?null:v-u)+'</td></tr>'
 }).join("");
 by("detail").textContent=round.value==="246"?"两组都装有跟踪。A 在符合条件时等一次真实排序器返回，50 μs 为停止阈值。B 记录同样的条件，实际短等为零。":"B 完全移除交接变换，A 不计触发次数。两边保留外层时钟。不能从卸载耗时推断确切队长。";
}
round.onchange=setup;pair.onchange=metric.onchange=at.oninput=draw;
graph.onclick=e=>{const r=graph.getBoundingClientRect();at.value=Math.floor(((e.clientX-r.left)*960/r.width-90)/850*(+at.max+1));draw()};
by("prev").onclick=()=>{at.stepDown();draw()};by("next").onclick=()=>{at.stepUp();draw()};setup();
</script></html>
"""


if __name__=="__main__":PAGE.write_bytes(render())
