"""Build a standalone, server-clock timeline from the audited task and click tables."""
import argparse
import json
from beyond_dispatch import rows,ROOT

OUTPUT=ROOT/"docs/admission.html"

def records():
    data=[]
    for n in (318,319):
        tasks={(t["job"],t["id"]):t for t in rows(n,"tasks")}
        for s in sorted(rows(n,"service"),key=lambda r:(r["job"],int(r["visit"]))):
            job=s["job"]
            ack=tasks[job,s["ack"]]
            use=tasks[job,s["task"]]
            deadline=int(use["added"])+int(s["added_lead"])
            def at(t,k):return int(t[k])-deadline
            if at(ack,"added")!=-int(s["ack_lead"]) or at(use,"posted")!=-int(s["arrival_lead"]):
                raise ValueError("misaligned task")
            data.append(dict(n=n,job=job,i=int(s["visit"]),id=int(s["task"]),ack=int(ack["value"]),
                confirm=at(ack,"added"),accepted=at(ack,"main"),finished=at(use,"main")-int(s["after_return"]),
                overlap=int(s["overlap"]),polls=int(s["remaining_polls"]),
                **{k:at(use,k) for k in ("posted","added","head","take","main")}))
    for r in rows(320,"click"):
        data.append(dict(n=320,job=r["job"],i=int(r["handler_step"]),id=int(r["id"]),
            **{k:int(r[k])-int(r["posted"]) for k in ("posted","added","head","take","main")},
            **{k:int(r[k]) for k in ("tick","tickEnd","wait","waitEnd")}))
    return data

def render():
    payload=json.dumps(records(),separators=(",",":"))
    return PAGE.replace("@DATA@",payload).encode("utf8")

def check_page():
    if OUTPUT.read_bytes()!=render():raise ValueError("regenerate docs/admission.html")

PAGE="""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>主线程何时看见点击 · Chronon</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5ef;color:#142d31;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1020px;padding:32px 22px;margin:auto}header,.nav,.item,footer{display:flex;align-items:center;justify-content:space-between;gap:12px}
header,footer{font-size:14px}header{border-top:4px solid #183d41;padding:16px 0 0}a{color:#146768}b{font-weight:650}
h1{font-size:clamp(24px,5vw,39px);margin:24px 0 .1em;letter-spacing:.015em}p{margin:.2em 0 1.3em;color:#445d60}
.nav{justify-content:flex-start;flex-wrap:wrap}select,button{font:inherit;font-size:15px;color:inherit;padding:8px 14px;border:1px solid #abbcba;border-radius:6px;background:white}
button{cursor:pointer}button:hover,button:focus-visible{background:#dbefea}button:disabled{opacity:.4;cursor:default}
#group{min-width:180px}#step{flex:auto}section{margin:20px 0 14px;padding:22px 26px 18px;background:#fff;border:1px solid #d8dfdb;border-radius:12px}
h2{margin:0 0 6px;font-size:21px}#detail{font-size:15px}.item{display:grid;grid-template-columns:145px 1fr 114px;font-size:14px;height:38px}
.axis{color:#5a6b68;height:26px;font-size:12px}.item span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.rail{position:relative;height:100%;background:linear-gradient(#e1e8e4,#e1e8e4) center/100% 1px no-repeat}
.rail:before,.dot{content:"";position:absolute;left:var(--zero);top:0;height:100%;width:1px;background:#b54529}
.dot{top:50%;height:12px;width:12px;border-radius:50%;transform:translate(-50%,-50%);background:#007267;box-shadow:0 0 0 3px white}
#chart{margin-bottom:16px}.ticks{display:flex;justify-content:space-between;font-variant-numeric:tabular-nums}
#legend{font-size:13px;color:#90432d}#note{font-size:15px;margin:0;border-top:1px solid #d4dfdb;padding-top:14px}
footer{flex-wrap:wrap;color:#566d6b}.mono{font-variant-numeric:tabular-nums}
@media(max-width:600px){main{padding:15px 10px}section{padding:16px 10px}.item{grid-template-columns:99px 1fr 80px;font-size:12px;gap:6px}#group{width:100%}header{font-size:12px}.axis{font-size:11px}h2{font-size:18px}}
</style></head><body><main>
<header><b>CHRONON　/　318–320</b><a href="stage-318-320.md">阅读阶段报告</a></header>
<h1>主线程何时看见点击</h1>
<p>98 次单刻放砖里有 40 次在换站前入队，全部在换站后才处理。另两次步行折返后，点击均在等待下一刻时处理并放成。</p>
<div class="nav"><select id="group" aria-label="选择实验与服务器"></select><button id="prev" aria-label="上一条">←</button><select id="step" aria-label="选择操作"></select><button id="next" aria-label="下一条">→</button></div>
<section><div aria-live="polite"><h2 id="title"></h2><p id="detail"></p></div>
<div id="legend"></div><div id="chart"></div><p id="note"></p></section>
<footer><span>每项都用本服单调时钟，横轴随样本缩放。右列单位为毫秒。</span><a id="source">查看原表</a></footer>
</main><script>
const data=@DATA@;
const el=id=>document.getElementById(id),group=el("group"),step=el("step");
const ms=n=>(n/1e6).toFixed(4), name=r=>r.n===320?"320  步行折返":r.n+"  "+r.job+"  ·  "+(r.n===318?"入队探针":Number(r.job[0])%2?"简化回调":"原回调");
for(const k of new Set(data.map(name)))group.add(new Option(k,k));
let series=[];
function selectGroup(){
 series=data.filter(r=>name(r)===group.value);
 step.replaceChildren();
 for(const [i,r] of series.entries())step.add(new Option(r.n===320?r.job+"  ·  第 "+r.i+" 刻":"驻留 "+r.i+"  ·  "+(r.added<0?"提前入队":"换站后入队"),i));
 draw()
}
function draw(){
 const r=series[step.selectedIndex],walk=r.n===320;
 el("prev").disabled=step.selectedIndex===0;el("next").disabled=step.selectedIndex===series.length-1;
 el("title").textContent=walk?"步行折返后放成一块砖":r.added<0?"点击提前 "+ms(-r.added)+" ms 入队，换站后距离检查失败":"换站后 "+ms(r.added)+" ms 才入队，距离检查失败";
 el("detail").textContent="任务 "+r.id+"　入队返回到首次看到队首 "+ms(r.head-r.added)+" ms，随后 "+((r.main-r.head)/1000).toFixed(1)+" μs 进入主线程处理器。";
 el("legend").textContent=walk?"红线为点击进入网络处理器的时刻":"红线为下一次传送命令开始的时刻";
 el("note").textContent=walk?"已停止传送，原服务器在等待下一刻时处理了用物。两次样本用于验证服务时机和存档，无法估计通常延迟。":r.added<0?"从入队到换站，主线程完成的队列检查为 "+r.polls+" 次。这段时间有 "+ms(r.overlap)+" ms 与卸载重叠。重叠时长不能直接当作可节省时间。":"用物任务在离开之后才交给队列。即使入队时立即处理，也已经错过原位置。";
 const rows=[["用物到服",r.posted],["用物入队返回",r.added],["看到用物队首",r.head],["用物出队",r.take],["主线程处理用物",r.main]];
 if(walk)rows.push(["本刻开始",r.tick,1],["本刻更新结束",r.tickEnd,1],["开始等待",r.wait,1],["结束等待",r.waitEnd,1]);
 else rows.push(["确认 "+r.ack+" 入队",r.confirm,1],["主线程处理确认",r.accepted,1],["下一命令开始",0,2],["传送返回",r.finished,2]);
 rows.sort((a,b)=>a[1]-b[1]);
 const low=rows[0][1],high=rows[rows.length-1][1],pad=(high-low)*.05;
 const lo=low-pad,hi=high+pad,pos=x=>100*(x-lo)/(hi-lo)+"%";
 const chart=el("chart");
 chart.style.setProperty("--zero",pos(0));
 chart.innerHTML='<div class="item axis"><span>事件</span><div class="ticks"><span>'+ms(lo)+'</span><span>'+ms(hi)+'</span></div><span>相对时间</span></div>';
 for(const [label,t,k=0] of rows){
   const line=document.createElement("div");line.className="item";
   line.innerHTML='<span>'+label+'</span><div class="rail"><i class="dot" style="left:'+pos(t)+';background:'+["#007267","#446a96","#b54529"][k]+'"></i></div><span>'+ms(t)+'</span>';
   chart.append(line)
 }
 el("source").href="../experiments/"+r.n+"/"+(walk?"click":"service")+".csv";
}
group.onchange=selectGroup;step.onchange=draw;
el("prev").onclick=()=>{step.selectedIndex--;draw()};
el("next").onclick=()=>{step.selectedIndex++;draw()};
selectGroup()
</script></body></html>
"""

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    if p.parse_args().check:check_page()
    else:OUTPUT.write_bytes(render())
