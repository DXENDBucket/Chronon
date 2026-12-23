"""Build a portable explorer of the actual first runnable, with no interpolated event times."""
import json
from beyond_dispatch import ROOT,rows

PAGE=ROOT/"docs/service.html"
KEYS="batch n step runStep pick send offer added head gate take run previous empty depth switched normal extra selection gateClock lastNormal lastExtra lastSelection passed denied lastMain update scan failed unloaded partial polls split prior".split()

def render():
    result=[]
    prior={}
    for e in rows(328,"samples328"):
        k=e["job"],int(e["batch"])
        prior[k]=int(e["all"])
        result.append([e["job"],prior.get((k[0],k[1]-1),0),*[int(e[k]) for k in KEYS],
            [list(map(int,s.split("/"))) for s in e["spans"].split()]])
    fields=["job","feedback",*KEYS,"spans"]
    return HTML.replace("@FIELDS@",json.dumps(fields)).replace("@ROWS@",json.dumps(result,separators=(",",":")))

HTML="""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 328 · 从派发到执行</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f6ef;color:#182e36;font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1030px;margin:auto;padding:32px 24px 52px}
header,.line,.nav,.legend{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}
header{font-size:12px;letter-spacing:1px;color:#466363;border-bottom:1px solid #bad0c6;padding-bottom:12px}
a{color:#006758}h1{font-size:clamp(28px,4vw,42px);line-height:1.25;letter-spacing:-1px;margin:24px 0 10px}
p{margin:6px 0 14px}strong{font-weight:650}small,.note{color:#536966;font-size:13px}
button,select{background:#fffefa;border:1px solid #9baea4;color:#163533;border-radius:6px;font:inherit;font-size:14px;padding:7px 12px;max-width:100%;cursor:pointer}
button:hover,button[aria-pressed=true]{color:white;background:#075e51;border-color:#075e51}
:focus-visible{outline:3px solid #d39238;outline-offset:2px}
.nav{justify-content:flex-start;margin:16px 0}.panel{background:#fffefa;border:1px solid #cdd7ce;border-radius:12px;padding:20px 24px}
#target{max-width:220px}#number{margin-left:auto}.line{gap:10px}
h2{font-size:22px;margin:0}#elapsed{font:650 26px "Cascadia Mono",monospace;color:#08695a}
.track{background:#ecf0e9;height:20px;position:relative;border-radius:3px;overflow:hidden}
.band{position:absolute;top:0;bottom:0;background:#168475}.amber{background:#dd993a}.dark{background:#264468}
.plot{display:grid;grid-template-columns:104px 1fr;gap:10px;margin:20px 0 8px;font-size:13px}
#axis{display:flex;justify-content:space-between;font-size:12px;color:#486663}
#summary{background:#edf4ed;padding:12px 15px;border-left:3px solid #168475;margin:18px 0 10px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:7px 4px;border-bottom:1px solid #e4e9df}
td:nth-child(2),th:nth-child(2){text-align:right;padding-right:20px;white-space:nowrap}
td:last-child{color:#4b6263}th{color:#42615e}td:nth-child(2){font-family:Consolas,monospace}
details{margin:15px 0}summary{cursor:pointer;color:#006a58}
@media(max-width:640px){main{padding:14px 12px}.panel{padding:14px 10px}#number{margin-left:0}
#target{max-width:185px}button,select{padding:7px}td,th{font-size:12px}
td:nth-child(2),th:nth-child(2){padding-right:7px}td:first-child{min-width:62px}.plot{grid-template-columns:84px 1fr}h2{font-size:19px}}
</style></head><body>
<main><header><strong>CHRONON　/　328　·　SERVICE</strong><a href="stage-328-330.md">阶段报告</a></header>
<h1>同刻发出，何时执行？</h1>
<p>两台诊断服的 132,304 批中，首项等待至少 10 ms 的有 <strong>762 批</strong>，其中 692 批入队前从临时截止切回常规截止。另有 101 批切回后等待较短。</p>
<div class="nav" id="links"></div>
<section class="panel">
<div class="line">
<select aria-label="筛选记录" id="mode"></select><small id="number"></small>
<div class="line"><button id="back" aria-label="上一批">←</button><select aria-label="选择批次" id="target"></select><button id="next" aria-label="下一批">→</button></div></div>
<hr style="border:none;border-top:1px solid #ced9cc;margin:18px 0">
<div class="line"><h2 id="title"></h2><strong id="elapsed"></strong></div>
<div id="detail" class="note"></div>
<div class="plot"><span>入队调用范围</span><div class="track" id="publish"></div>
<span>返回至队首</span><div class="track" id="queue"></div>
<span>卸载重叠</span><div class="track" id="scan"></div>
<span>队首至执行</span><div class="track" id="start"></div>
<span></span><div id="axis"></div></div>
<div class="note">每批单独缩放，从发送记录到执行记录。极短的正区间至少显示 1 像素。</div>
<p id="summary"></p>
<table><thead><tr><th>观察点</th><th>相对发送 / μs</th><th>实际记录</th></tr></thead><tbody id="evidence"></tbody></table>
<details><summary>时钟与归因边界</summary><p id="raw"></p>
<p>同一任务的入队调用前后夹住发布时刻。消费者可能早于发送端记录返回。队首时间取原检查后的观察点，不能精确定位队列内部读写。最近一次时钟比较未必对应这次取出，嵌套检查还可绕过资格判断。</p>
<p>卸载重叠只统计入队返回至看到队首之间的交集。只把完整覆盖的卸载段计入失败数与实际卸载数。一次失败可以是同一持有者的重复尝试。两服、各项工作和各列时间不能相加当作可省时间。</p></details>
</section>
<p class="note">按发送刻 2 至 1536 统计。样本表含长等待、跨刻、严格切换、各自前后批和第 641 刻。0BM 使用原回复，1BM 试验直接回复。单次诊断不用于比较性能。<a href="../experiments/328/samples328.csv">下载样本</a> · <a href="../experiments/328/README.md">查看定义</a></p></main>
<script>
const fields=@FIELDS@, records=@ROWS@.map(row=>Object.fromEntries(fields.map((k,i)=>[k,row[i]])))
const $=id=>document.getElementById(id), fmt=n=>n.toLocaleString("zh-CN")
const span=n=>n>=1000000?(n/1000000).toFixed(4)+" ms":(n/1000).toFixed(1)+" μs"
const long=r=>r.run-r.send>=10000000
const groups=[["全部样本",()=>true],["长等待",long],["长等且刚切回",r=>long(r)&&r.split],["长等且上次看到别项",r=>long(r)&&r.prior],
["刚切回但短等",r=>!long(r)&&r.split],["长等且同刻",r=>long(r)&&r.step===r.runStep],["第 641 刻",r=>r.step===641]]
let part=[],index=0
groups.forEach(([name],i)=>$("mode").add(new Option(name,i)))
const examples=[[12851,"同刻执行"],[12852,"下一刻执行"],[1796,"切回后短等"],[11391,"前面还有任务"]]
for(let [batch,label] of examples){
 const b=document.createElement("button")
 b.textContent=label+" · "+batch
 b.onclick=()=>select(0,batch)
 $("links").append(b)
}
function select(mode,batch){
 $("mode").value=mode
 part=records.filter(groups[mode][1])
 index=batch?part.findIndex(r=>r.batch===batch&&r.job==="0BM"):0
 $("target").replaceChildren(...part.map((r,i)=>new Option(r.job+" / "+r.batch,i)))
 show()
}
function band(id,x,y,r,style=""){
 if(y<=x)return
 let node=document.createElement("div"),len=r.run-r.send
 node.className="band "+style
 node.style.left="min(calc(100% - 1px),"+100*(x-r.send)/len+"%)"
 node.style.width="max(1px,"+100*(y-x)/len+"%)"
 node.title=span(y-x)
 $(id).append(node)
}
function show(){
 const r=part[index],d=r.run-r.send,lo=Math.max(0,r.head-r.added)
 $("number").textContent=fmt(index+1)+" / "+fmt(part.length)
 $("target").value=index
 Array.from($("links").children).forEach((btn,i)=>btn.setAttribute("aria-pressed",r.job==="0BM"&&examples[i][0]===r.batch))
 $("title").textContent=r.job+"　批次 "+r.batch
 $("elapsed").textContent=span(d)
 $("detail").textContent="第 "+r.step+" 刻发出 → 第 "+r.runStep+" 刻执行 · "+r.n+" 项 · "+(r.job==="0BM"?"原回复":"直接回复")
 for(let k of ["publish","queue","scan","start"])$(k).replaceChildren()
 band("publish",r.offer,Math.min(r.run,r.added),r,"dark")
 band("queue",r.added,r.head,r)
 band("start",r.head,r.run,r,"dark")
 for(let [frame,x,y] of r.spans)band("scan",Math.max(r.added,x),Math.min(r.head,y),r,"amber")
 $("axis").innerHTML="<span>0</span><span>"+span(d/2)+"</span><span>"+span(d)+"</span>"
 let msg=r.split?"队列检查为空，随后切回已过期的常规截止。这一项入队返回时，旧的临时截止还没到。":r.prior?"入队返回之后，上一次队首检查已见到其他任务。":"这条记录不满足空队列、切回与两种截止时间的严格顺序。"
 $("summary").textContent=msg+" 从入队返回至队首记录共 "+span(lo)+"，与主世界卸载重叠 "+span(r.scan)+"。"
 const list=[]
 const add=(name,time,desc)=>{if(time>0)list.push([name,time,desc])}
 const stamp=x=>((x-r.send)/1000).toLocaleString("zh-CN",{minimumFractionDigits:1,maximumFractionDigits:1})
 const dated=x=>stamp(x)+" μs"
 add("上批反馈",r.feedback,"上一批整批回调入口，距离本次取到批次 "+span(r.pick-r.feedback))
 add("取到批次",r.pick,"原排序器返回非空批次")
 add("发送",r.send,"准备调用主通道")
 add("入队前",r.offer,"任务与执行器均已核对")
 add("入队返回",r.added,"原队列接受")
 add("上次队首",r.previous,r.previous===r.empty?"队列为空":"看到另一项")
 if(r.switched>=Math.min(r.pick,r.previous))add("切回常规",r.switched,"常规截止 "+dated(r.normal)+"，临时截止 "+dated(r.extra))
 if(r.lastMain>=r.send)add("普通任务",r.lastMain,"最近一次普通队列检查成功")
 if(r.update>=r.send)add("区块更新",r.update,"最近一次更新提前返回")
 for(let [frame,x,y] of r.spans){
   add("卸载开始",x,"主世界卸载记录 "+frame+"（按顺序编号）")
   add("卸载结束",y,r.partial?"仅计入相交时间":"生成引用失败 "+fmt(r.failed)+" 次，实际卸载 "+fmt(r.unloaded))
 }
 const limit=r.lastSelection?r.lastExtra:r.lastNormal
 if(r.gateClock)add("最近时间门",r.gateClock,(r.lastSelection?"临时":"常规")+"截止 "+dated(limit)+(r.gateClock<limit?"，通过":"，未通过"))
 add("看到队首",r.head,"同一任务，深度 "+r.depth)
 add("资格返回",r.gate,"允许取出")
 add("取出",r.take,r.depth?"嵌套检查绕过资格调用":"实际移除")
 add("执行",r.run,"即将调用任务体")
 $("evidence").innerHTML=list.sort((a,b)=>a[1]-b[1]).map(([label,t,desc])=>"<tr><td>"+label+"</td><td>"+stamp(t)+"</td><td>"+desc+"</td></tr>").join("")
 $("raw").textContent="发送时刻 "+fmt(r.send)+" ns。发布至队首记录的区间为 "+span(lo)+" 至 "+span(r.head-r.offer)+"。入队前与看到队首两次取样之间，普通队列检查计数增加 "+r.polls+"。"
}
$("mode").onchange=()=>select(+$("mode").value)
$("target").onchange=()=>{index=+$("target").value;show()}
function step(x){index=(index+x+part.length)%part.length;show()}
$("next").onclick=()=>step(1)
$("back").onclick=()=>step(-1)
select(0,12852)
</script></body></html>
"""

if __name__=="__main__":PAGE.write_text(render(),encoding="utf8",newline="\n")
