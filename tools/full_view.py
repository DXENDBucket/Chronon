"""Self-contained FULL queue and reply explorer. Time attribution uses only the observed identities."""
from collections import defaultdict
import json
from beyond_dispatch import ROOT,rows

PAGE=ROOT/"docs/full.html"

def data():
    result=[]
    for n in (325,"325/wide"):
        blocking=rows(n,"blocking")
        tasks={r["task"] for r in blocking}
        direct={r["task"]:r for r in rows(n,"answers") if r["job"]=="1BM" and r["task"] in tasks and r["origin"]=="handle"}
        choices=defaultdict(list)
        shadows=defaultdict(list)
        for r in rows(n,"choices"):
            choices[r["work"]].append([r["phase"],*[int(r[k]) for k in
                ("tick","batch","want","rank","items","mask")],int(r["first_run"])-int(r["offer"])])
        for r in rows(n,"shadow"):
            shadows[r["work"]].append([int(r[k]) for k in ("slot","slot_id","requested","retired")])
        series=[int(r["pending"]) for r in rows(n,"period325") if r["job"]=="1BM" and 1<=int(r["tick"])<=1536]
        if len(series)!=1536:raise ValueError("missing samples")
        cases=[]
        for row in blocking:
            r=direct[row["task"]]
            if r["work"]!=row["work"] or r["seq"]!=row["seq"]:raise ValueError("wrong wait")
            item={k:int(row[k]) for k in ("task","node","work","old_holders","added","chosen","called",
                "higher","equal","high5","equal5","packing_ns","offered_ns","work_or_listen_ns","feedback_ns","other_ns","wait_ns")}
            item.update({k:int(r[k]) for k in ("fid","cancel","start","resumed","span_ns")})
            cases.append(dict(**item,choices=choices[row["work"]],early=shadows[row["work"]]))
        result.append(dict(series=series,cases=sorted(cases,key=lambda e:-e["span_ns"])))
    return json.dumps(result,separators=(",",":"))

TEMPLATE="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chronon 325 · 谁先收到回复</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f7f6f0;color:#162f34;font:15px/1.72 system-ui,'Microsoft Yahei',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1010px;padding:32px 24px 60px;margin:auto}
nav,footer,.controls,.line{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
nav,footer{justify-content:space-between;color:#426263}
nav{font-weight:650;letter-spacing:.09em}
h1{font-size:clamp(28px,4.5vw,48px);margin:20px 0 0;letter-spacing:-.035em}
h2{font-size:19px;margin:0 0 12px}
p{margin:6px 0 18px}
a{color:#006f66}
section{padding:20px 24px;margin:14px 0;background:#fff;border:1px solid #d3ddd8;border-radius:12px}
.controls{margin:24px 0 20px;gap:8px}
select,button{max-width:100%;font:inherit;font-weight:550;color:inherit;background:white;padding:9px 12px;border:1px solid #a8bdba;border-radius:7px;cursor:pointer}
button:hover{background:#d6ebe4}
#pick{flex:1}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.cards div{background:#153e42;color:#cef3e7;padding:14px 16px;border-radius:9px}
strong{display:block;font-size:24px;color:#fff}
small,footer,.note{font-size:13px;color:#507071}
#chart{display:block;width:100%;height:138px;cursor:crosshair}
input{width:100%;margin:12px 0;accent-color:#007c6d}
.line{justify-content:space-between;font-weight:600;font-size:14px}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:right}
th,td{padding:8px 4px;border-bottom:1px solid #dde6df}
td:first-child,th:first-child{text-align:left}
.scroll{overflow-x:auto}
#batches{min-width:558px}
#batches tbody tr:last-child{color:#006f63;background:#e8f6ed}
#costs{display:flex;flex-wrap:wrap;gap:8px 24px;color:#456763;margin:8px 0}
#costs span{white-space:nowrap}#costs b{color:#173e41}
#flag{color:#a44d15}
#replies td:nth-child(3){color:#9f4813}
@media(max-width:640px){main{padding:18px 12px}section{padding:14px}.cards{grid-template-columns:repeat(2,1fr);gap:6px}.cards div{padding:12px}strong{font-size:21px}#pick{flex:1 0 100%}table{font-size:13px}}
</style>
<body><main>
<nav>CHRONON / 325 <a href="stage-325-327.md">研究记录 ↗</a></nav>
<h1>谁先收到 FULL 回复</h1>
<p>沿一项长等待，看主线程先执行了哪些批次，同一区块的其他任务何时恢复。两组各取 1BM 诊断服，编号在组内有效。</p>
<div class="controls">
<select id="group" aria-label="观察范围"><option value="0">首对 · 28 次长等待</option><option value="1">补测 · 192 次长等待</option></select>
<select id="pick" aria-label="选择任务"></select>
<button id="prev">上一项</button><button id="next">下一项</button></div>
<div id="summary" class="cards"></div>
<section>
<h2>主通道还有多少项待选</h2>
<div class="line"><span id="scope"></span><span id="flag">第 769 刻停发</span></div>
<canvas id="chart" aria-label="各刻结束时的待选量，浅绿标记本次排队范围"></canvas>
<div class="line"><span>1</span><output id="count"></output><span>1,536</span></div>
<input type="range" id="tick" min="1" max="1536" aria-label="查看指定刻">
<small>浅绿区间从这项工作登记到被选，橙色标记为停发。拖动滑块查看每刻结束时的待选项数。图中横轴为刻，表内耗时按实测墙钟。</small>
</section>
<section>
<h2>从进入排序队列到被选</h2><p id="reason"></p><div id="costs"></div>
<p class="note">按每批与登记到被选区间的交集分解。投递前至首次执行包含提交本身。并行等待之间有重叠，不可相加。</p>
<div class="scroll"><table id="batches"><thead><tr><th>选择机会</th><th>刻</th><th>批次</th><th>自身等级</th><th>胜出等级</th><th>项数</th><th>首项等候 ms</th></tr></thead><tbody id="wins"></tbody></table></div>
<p class="note">等级数值越小越先选。同级按实际坐标队列顺序。末档与最后一次落选可能指向同一批。</p>
</section>
<section>
<h2 id="holder"></h2>
<p id="story"></p>
<table id="replies"><thead><tr><th>任务</th><th>Future</th><th>回复</th><th>开始刻</th><th>恢复刻</th></tr></thead><tbody id="reply"></tbody></table>
<small>只列出本次直接等待期间已恢复的同持有者失效回复。补测还发现五例后来者收到成功回复，详见<a href="../experiments/325/wide/shared325.csv">同一工作再次使用</a>。</small>
</section>
<footer>同一份八地工厂快照 · 1.21.1 · 细探针开启<a id="csv">逐项时间表 ↗</a></footer>
</main>
<script>
const data=__DATA__,el=id=>document.getElementById(id),ms=n=>(n/1e6).toFixed(3),sec=n=>(n/1e9).toFixed(3),fmt=n=>n.toLocaleString('en-US')
let set,cur
function chart(){
 const canvas=el('chart'),ratio=window.devicePixelRatio||1,w=canvas.clientWidth,h=138
 canvas.width=w*ratio;canvas.height=h*ratio
 const g=canvas.getContext('2d'),x=t=>(t-1)/1535*w,y=q=>h-8-q/Math.max(...set.series)*120,t=Number(el('tick').value)
 g.scale(ratio,ratio);g.fillStyle='#e1f2e9';g.fillRect(x(cur.added),0,x(cur.chosen)-x(cur.added),h)
 const peak=Math.max(...set.series)
 g.strokeStyle='#087368';g.lineWidth=1.6;g.beginPath()
 set.series.forEach((v,i)=>g.lineTo(x(i+1),h-8-v/peak*120));g.stroke()
 for(const [v,c] of [[769,'#c16b21'],[t,'#22384c']]){g.strokeStyle=c;g.beginPath();g.moveTo(x(v),0);g.lineTo(x(v),h);g.stroke()}
 g.fillStyle='#c16b21';g.beginPath();g.moveTo(x(769)-6,0);g.lineTo(x(769)+6,0);g.lineTo(x(769),8);g.fill()
 g.fillStyle='#193740';g.beginPath();g.arc(x(t),y(set.series[t-1]),4,0,7);g.fill()
 el('count').textContent='第 '+fmt(t)+' 刻 · 待选 '+fmt(set.series[t-1])+' 项'
}
function tr(...args){return '<tr>'+args.map(v=>'<td>'+v+'</td>').join('')+'</tr>'}
function show(){
 const c=cur=set.cases[Number(el('pick').value)]
 el('summary').innerHTML=[['等待任务',c.task],['等待到恢复',sec(c.span_ns)+' s'],['登记到被选',sec(c.wait_ns)+' s'],['持有旧票目标',c.old_holders+' 处']].map(([k,v])=>'<div>'+k+'<strong>'+v+'</strong></div>').join('')
 el('scope').textContent='工作 '+c.work+' · 第 '+c.added+' 至 '+c.chosen+' 刻'
 el('reason').textContent='先后输给 '+c.higher+' 批更高优先级、'+c.equal+' 批同级。其他批次从首项投递前到首次执行，覆盖本次排队的 '+(100*c.offered_ns/c.wait_ns).toFixed(2)+'%。'
 el('costs').innerHTML=['准备投递','等主线程开始','执行或注册','反馈','其余'].map((n,i)=>'<span>'+n+' <b>'+ms([c.packing_ns,c.offered_ns,c.work_or_listen_ns,c.feedback_ns,c.other_ns][i])+' ms</b></span>').join(' ')
 el('wins').innerHTML=c.choices.map(([phase,t,b,w,r,n,mask,wait])=>tr(({tail:'末档最后落选',last:'最后一次落选',won:'被选'})[phase],t,b,w,r,n,ms(wait))).join('')
 el('holder').textContent='持有者 '+c.node+' 的回复'
 el('story').textContent='任务 '+c.task+' 在第 '+c.cancel+' 刻已标记取消，到第 '+c.resumed+' 刻才恢复。期间记录到 '+c.early.length+' 次同一持有者上的失效回复。'
 el('reply').innerHTML=c.early.map(([task,fid,start,end])=>tr(task,fid,'降级失效',start,end)).join('')+tr(c.task,c.fid,'直接成功',c.start,c.resumed)
 el('tick').value=Math.min(768,c.chosen);chart()
}
function select(){
 set=data[Number(el('group').value)]
 el('pick').innerHTML=set.cases.map((c,i)=>'<option value="'+i+'">任务 '+c.task+' · '+sec(c.span_ns)+' 秒</option>').join('')
 el('csv').href='../experiments/325/'+(el('group').value==='1'?'wide/':'')+'blocking.csv'
 show()
}
el('prev').onclick=()=>{el('pick').selectedIndex=(el('pick').selectedIndex+set.cases.length-1)%set.cases.length;show()}
el('next').onclick=()=>{el('pick').selectedIndex=(el('pick').selectedIndex+1)%set.cases.length;show()}
el('chart').onclick=e=>{el('tick').value=Math.round(e.offsetX/el('chart').clientWidth*1535)+1;chart()}
el('group').onchange=select;el('pick').onchange=show;el('tick').oninput=chart;window.onresize=chart;select()
</script></body></html>
"""

def render():return TEMPLATE.replace("__DATA__",data())

if __name__=="__main__":PAGE.write_text(render(),encoding="utf8",newline="\n")
