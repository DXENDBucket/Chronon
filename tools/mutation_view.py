"""Inspect individual observed ticks. Never add independently calculated medians."""
import argparse
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def dataset():
    data={}
    for n in (166,167,168,171):
        folder=ROOT/f"experiments/{n}"
        for name in (("terminal",) if n==171 else ("boundaries","terminal")):
            with (folder/(name+".csv")).open(encoding="utf8") as f:
                for row in csv.DictReader(f):
                    tick=int(row["step"])
                    if n==168 and (name=="terminal" or tick%512 not in (0,504)):
                        continue
                    if n==171 and tick not in (1024,1032):
                        continue
                    group=str(n)
                    if n==167:
                        group+="-"+str(int(row["made"]))
                    cell=data.setdefault(group,{}).setdefault(tick,[])
                    key=row["job"]
                    parts=[float(row[k]) for k in ("ms","input_ms","check_ms","dispatch_ms")]
                    if sum(parts[1:])>parts[0]+1e-5 or any(r[0]==key for r in cell):
                        raise ValueError((key,tick))
                    cell.append([key,*parts,int(row["encodes"]),int(row["possible"])])
    expected={"166":(7,15),"167-155648":(7,2),"167-233472":(7,2),"167-311296":(7,6),"168":(47,2),"171":(2,6)}
    if set(expected)!=set(data):
        raise ValueError("scope")
    for k,(count,width) in expected.items():
        if len(data[k])!=count or any(len(rows)!=width for rows in data[k].values()):
            raise ValueError(k)
    return data


def render():
    body=json.dumps(dataset(),ensure_ascii=False,separators=(",",":"))
    return PAGE.replace("@DATA@",body).encode("utf8")


PAGE="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>一次同步交付的代价 · Chronon</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#10171b;color:#ecf1f1;font:15px/1.55 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:3vw 4vw}header{color:#a5cfca;letter-spacing:.18em;font:600 13px monospace}
h1{font-size:clamp(24px,4.5vw,46px);margin:.3em 0}p,footer{color:#b3c4c8}a{color:#87dccb}
nav,.legend{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:20px 0}
select,button{background:#1f3036;color:white;border:1px solid #486168;border-radius:5px;padding:8px;font:inherit}
button{cursor:pointer}button:disabled{opacity:.4;cursor:default}
section{padding:14px 0;border-block:1px solid #39484c;font-variant-numeric:tabular-nums}
.row{display:grid;grid-template-columns:84px 1fr 95px 58px;align-items:center;gap:10px;padding:5px;font:14px monospace}
.row:hover,.row:focus{background:#273334}strong{text-align:right;font-weight:500}strong.hot{color:#ffb088}
.plot{display:flex;position:relative;height:18px;background:#1e282c}.plot:after{content:'';position:absolute;left:var(--line);top:-4px;height:26px;border-left:1px dashed #ffeece}
.glyph{color:#f4c68e}.legend i{display:inline-block;width:12px;height:12px;margin-right:6px}
.a{background:#efa767}.b{background:#c9adfb}.c{background:#59d4c0}.d{background:#6e858f}
#detail{min-height:3.2em;padding:12px 6px;color:#e2f4f3}footer{margin:1.8em 0}
@media(max-width:520px){.row{grid-template-columns:56px 1fr 69px 28px;gap:6px;font-size:12px}.legend{font-size:13px}}
</style><main>
<header>CHRONON　/　BEYOND MUTATION</header><h1>一次同步交付的代价</h1>
<p>每条横线对应一个 JVM 里的一个完整服务端工作刻。虚线标记 50 ms，切换刻时横轴自动缩放。点选或用 Tab 聚焦可看分项。</p>
<nav><select id="group" aria-label="规模">
<option value="166">272,384 · 五种输入对照</option><option value="167-155648">155,648 · 双栈</option>
<option value="167-233472">233,472 · 双栈</option><option value="167-311296">311,296 · 双栈</option>
<option value="168">61,440 · 24 栈长测</option><option value="171">272,384 · 管线排空</option></select>
<button id="prev" aria-label="上一个采样刻">←</button><select id="tick" aria-label="采样刻"></select>
<button id="next" aria-label="下一个采样刻">→</button></nav>
<p id="key"></p><div class="legend"><span><i class="a"></i>输入和驱动</span><span><i class="b"></i>复核</span>
<span><i class="c"></i>有序交付</span><span><i class="d"></i>其余或未分段</span><span id="axis"></span></div>
<section id="bars"></section><div id="detail" aria-live="polite"></div>
<footer>标记 G 表示可能与 GC 暂停重叠，S 表示当刻有目标区块编码。编码和暂停可能落在已有分段内，不能叠加。
有序交付包含宿主事件与提交。没有分段钟或回退到原路径的时间都落在灰色区域。
<p>原始记录见 <a id="report"></a>　·　<a href="stage-165-171.md">阶段结论</a></p></footer></main>
<script>
const data=@DATA@, get=id=>document.getElementById(id);
const group=get("group"), tick=get("tick"), bar=get("bars"), detail=get("detail");
function choose(){
 const g=group.value, close=g==="171";
 get("key").textContent=close?"P 范围补料后逐台排空　C 两个在途阶段都按有序流提交":
 g==="166"?"O 原路径关分段钟　P 原路径　H 宿主逐桶　E 引擎逐条　C 范围":"P 原路径　C 范围补料";
 const a=get("report"), n=g.split("-")[0]; a.href="../experiments/"+n+"/README.md";a.textContent="第 "+n+" 轮";
 tick.replaceChildren();
 for(const k of Object.keys(data[g])){
  const label=close?(+k===1024?"漏斗排空":"压机排空"):
   ({"496":"耗尽前","504":"耗尽","512":"补料","520":"补料后","1016":"最后一次耗尽","1024":"漏斗排空","1032":"压机排空"}[k]||(+k%512?"耗尽":"补料"));
  tick.add(new Option("k"+k+"　"+label,k));
 }
 tick.value=close?"1024":"512"; draw();
}
function draw(){
 const rows=data[group.value][tick.value], limit=Math.max(60,Math.ceil(Math.max(...rows.map(r=>r[1]))/10)*10);
 bar.replaceChildren();bar.style.setProperty("--line",5000/limit+"%");
 get("axis").textContent="0 – "+limit+" ms";
 get("prev").disabled=tick.selectedIndex===0;get("next").disabled=tick.selectedIndex===tick.length-1;
 rows.forEach(([job,total,input,check,dispatch,enc,gc],i)=>{
  const row=document.createElement("div");row.className="row";row.tabIndex=0;
  const rest=Math.max(0,total-input-check-dispatch),parts=[input,check,dispatch,rest];
  const text=job+"　输入 "+input.toFixed(3)+"　复核 "+check.toFixed(3)+"　交付 "+dispatch.toFixed(3)+"　其余 "+rest.toFixed(3)+" ms　编码 "+enc+" 次";
  row.setAttribute("aria-label",text);
  row.innerHTML="<span>"+job+"</span><div class=plot>"+parts.map((v,k)=>"<i class="+"abcd"[k]+" style='width:"+100*v/limit+"%'></i>").join("")+
   "</div><strong class='"+(total>50?"hot":"")+"'>"+total.toFixed(2)+" ms</strong><span class=glyph>"+(gc?"G ":"")+(enc?"S":"")+"</span>";
  const update=()=>{detail.textContent=text};row.onfocus=row.onclick=row.onmouseenter=update;
  if(!i)update();bar.append(row);
 });
}
group.onchange=choose;tick.onchange=draw;
get("prev").onclick=()=>{tick.selectedIndex--;draw()};get("next").onclick=()=>{tick.selectedIndex++;draw()};choose();
</script></html>
"""


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.parse_args().output.write_bytes(render())
