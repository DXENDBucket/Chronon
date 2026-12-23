"""Offline server-clock comparison of every unload pass. No browser fetches."""
import json
from collections import defaultdict
from beyond_dispatch import ROOT,rows

PAGE=ROOT/"docs/retry.html"

def data():
    series=[]
    for n in (321,322,323):
        groups=defaultdict(dict)
        for e in rows(n,"passes"):
            target=groups[e["job"]]
            tick=int(e["tick"])
            # A list rather than an overwrite for the two calls on tick 769.
            target.setdefault(tick,[]).append([int(e[k]) for k in (
                "station","next","queued","polls","revived","refused","open","unload","gate","duration")])
        for j,clock in sorted(groups.items()):
            if set(clock)!=set(range(2,1537)) or len(clock[769])!=2:raise ValueError("broken clock")
            def item(tick):
                group=clock[tick]
                first=group[0]
                count=lambda i:sum(r[i] for r in group)
                return [*first[:3],count(3),count(4),count(5),group[-1][6],count(7),
                        first[8],round(count(9)/1e6,3),len(group)]
            series.append(dict(n=319 if n==321 else n,j=j,values=[item(i) for i in range(2,1537)]))
    return json.dumps(series,separators=(",",":"))

def render():
    return TEMPLATE.replace("@SAMPLES@",data()).encode("utf8")

def check_page():
    if PAGE.read_bytes()!=render():raise ValueError("regenerate retry.html")

TEMPLATE="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>卸载重试 · Chronon</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}
body{background:#f7f7f3;color:#182f33;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;margin:0}
main{max-width:1140px;padding:26px 22px;margin:auto}
header,.nav,footer,.legend{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,footer{justify-content:space-between;font-size:14px}
header{border-top:4px solid;padding-top:12px}h1{font-size:clamp(24px,4vw,35px);margin:15px 0 4px}
p{color:#405c60;margin:0 0 14px}a{color:#146563}button{border:1px solid #c4d0ca;background:white;border-radius:6px;padding:6px 12px;color:inherit;cursor:pointer;font:inherit}
button:hover{background:#def0e7}#tick{width:100%;accent-color:#a63323;margin:9px 0}
#label{color:#99271d;font-size:20px;font-variant-numeric:tabular-nums}
.panel{margin:12px 0;padding:16px;background:white;border:1px solid #d5dfd9;border-radius:12px}
.legend{font-size:13px;color:#36565d;gap:15px}.dot{display:inline-block;width:14px;height:10px;margin-right:4px}
.inner{overflow:auto}table{width:100%;min-width:850px;border-spacing:0;font-size:13px;text-align:right;font-variant-numeric:tabular-nums}
th{font-weight:550;color:#3b5658}td,th{padding:5px 6px;white-space:nowrap}
td:first-child,th:first-child{background:white;position:sticky;left:0;z-index:1;text-align:left}
tr:hover td{background:#f5f4ea}.first td{border-top:2px solid #dfe6e2}.bar{width:36%;min-width:225px}
canvas{width:100%;height:22px;display:block;cursor:crosshair}strong{font-weight:640}#caption{margin:10px 0 0;font-size:14px}
em{color:#a43020;font-style:normal;font-weight:600}footer{margin-top:10px}
@media(max-width:680px){main{padding:16px 10px}.panel{padding:10px}.nav{gap:6px}button{padding:5px 9px;font-size:14px}}
</style></head><body>
<main><header><b>CHRONON　/　BEYOND RETRY</b><a href="stage-321-324.md">阶段报告</a></header>
<h1>相同的换站命令，重试持续了多久</h1>
<p>每行代表一台独立服。点击任意横条或拖动滑块，对齐同一刻的主世界记录。第 768 刻后停止换站，维持双人在线。</p>
<div class="nav"><strong id="label"></strong><button id="less">上一刻</button><button id="more">下一刻</button>
<button data-at="495">短暂占用</button><button data-at="517">长期占用</button><button data-at="559">第 559 刻</button><button data-at="560">下一次检查</button><button data-at="768">停发前</button><button data-at="868">0BM 归还引用</button></div>
<input id="tick" type="range" min="2" max="1536" value="559" aria-label="选择记录刻">
<div class="legend"><span><i class="dot" style="background:#edf1eb"></i>没有失败</span><span><i class="dot" style="background:#92c8b4"></i>失败不足十万次</span><span><i class="dot" style="background:#14685e"></i>至少十万次</span><span><i class="dot" style="background:#d19a36"></i>队列非空但未出队</span><span>红线为选中刻</span></div>
<div class="panel"><div class="inner"><table><thead><tr><th>独立服</th><th>当前 → 命令</th><th class="bar">2　　　　　768　│　恢复至 1,536</th><th>初始队长</th><th>首判</th><th>取回</th><th>失败次数</th><th>未结票</th><th>卸载列</th><th>耗时 ms</th></tr></thead><tbody id="body"></tbody></table></div>
<p id="caption"></p></div>
<p>319 的奇数服简化回调。322 和 323 均使用原回调链，奇数服换成同步数组 FIFO。322 另开对象追踪。取回数由相邻两次待移除表的差额得到，计在后一次。首判指回调阶段第一次时间判断，旧服没有这个标记。</p>
<footer><a href="../experiments/321/transition.csv">319 交界记录</a><a href="../experiments/322/cohorts.csv">322 生成引用</a><a href="../experiments/323/outcome.csv">323 实服结果</a></footer>
</main><script>
const all=@SAMPLES@,el=id=>document.getElementById(id),tick=el("tick");
const count=n=>n.toLocaleString("zh-CN");
function go(to){tick.value=to;update()}
const charts=all.map((r,i)=>{
 const row=el("body").insertRow();
 if(!i||all[i-1].n!==r.n)row.className="first";
 const c=Array.from({length:10},()=>row.insertCell());
 c[0].innerHTML="<b>"+r.n+" · "+r.j+"</b>";
 c[2].className="bar";
 const canvas=document.createElement("canvas");
 canvas.width=1535;canvas.height=26;c[2].append(canvas);
 canvas.onclick=e=>go(2+Math.floor(e.offsetX/Math.max(1,canvas.clientWidth)*1535));
 const ctx=canvas.getContext("2d");
 const background=document.createElement("canvas");background.width=1535;background.height=26;
 const layer=background.getContext("2d");
 r.values.forEach((v,i)=>{
   layer.fillStyle=v[5]>=100000?"#14685e":v[5]?"#92c8b4":"#edf1eb";layer.fillRect(i,0,1,26)
 });
 r.values.forEach((v,i)=>{
   if(v[2]&&!v[3]){layer.fillStyle="#d19a36";layer.fillRect(i-2,0,5,26)}
 });
 layer.fillStyle="#607774";layer.fillRect(767,0,3,26);
 return k=>{
   const v=r.values[k-2];
   ctx.drawImage(background,0,0);ctx.fillStyle="#ba3120";ctx.fillRect(k-4,0,5,26);
   c[1].textContent=v[0]+(v[1]===-1?"":" → "+v[1]);
   c[3].innerHTML=v[2]&&!v[3]?"<em>"+count(v[2])+"</em>":count(v[2]);
   c[4].textContent=["—","关","开"][v[8]+1];
   c[5].textContent=count(v[4]);c[6].innerHTML=v[5]?"<b>"+count(v[5])+"</b>":"0";
   c[7].textContent=count(v[6]);c[8].textContent=count(v[7]);c[9].textContent=v[9].toFixed(3)
 }
});
function update(){
 const k=Number(tick.value);el("label").textContent="第 "+count(k)+" 刻";
 charts.forEach(draw=>draw(k));el("less").disabled=k===2;el("more").disabled=k===1536;
 const note={495:"322 · 0BM 留下 200 张票。随后取回的 25 个目标很快释放，下一刻没有失败。",
 517:"322 · 0BM 留下 200 张票。随后取回 51 个目标，其中 18 个持有者持续失败到停发后。",
 559:"319 · 2BM 和 3BM 都留下 200 张票。切换到 560 查看取回、失效和未结票的差别。",
 560:"319 · 2BM 的 16 次取回留下 14 张未结票，3BM 的 32 次留下 28 张。",
 769:"这一刻有两次调用。显示第一次的队长和时间判断，最后一次的未结票，其他计数与耗时求和。",
 868:"322 · 0BM 的任务 102524 在这一刻释放了最后的引用。"};
 el("caption").textContent=note[k]||"坐标按区块 X 计。耗时为卸载探针进入到退出，未结票仍可能在等待保存依赖。"
}
tick.oninput=update;el("less").onclick=()=>go(Number(tick.value)-1);el("more").onclick=()=>go(Number(tick.value)+1);
document.querySelectorAll("[data-at]").forEach(btn=>btn.onclick=()=>go(btn.dataset.at));update()
</script></body></html>
"""

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    if p.parse_args().check:check_page()
    else:PAGE.write_bytes(render())
