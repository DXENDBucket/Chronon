// Exercise every data selection without opening a browser on the user's desktop.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm'), assert=require('node:assert/strict');
const page=fs.readFileSync(path.join(__dirname,"../docs/progress.html"),"utf8");
const nodes={};
for(const [,id] of page.matchAll(/id="(\w+)"/g)) nodes[id]={value:"0",innerHTML:""};
const {round,pair,metric,at,graph,values}=nodes;
round.value="246";pair.value="0RM";at.value="20";
vm.runInNewContext(page.split("<script>")[1].split("</script>")[0],{document:{getElementById:id=>nodes[id]}});
for(const n of ["246","247"]){
    round.value=n;round.onchange();
    const cols=n==="246"?10:5;
    for(const trial of ["0RM","1RM","2RM","0HM"]){
        pair.value=trial;
        for(let m=0;m<cols;m++){
            metric.value=String(m);
            for(const i of [0,12,23,n==="246"?47:23]){
                at.value=String(i);at.oninput();
                assert.equal(values.innerHTML.match(/<tr>/g).length,cols);
                assert(!/undefined|NaN/.test(values.innerHTML+graph.innerHTML));
                assert.equal(graph.innerHTML.match(/<polyline/g).length,2);
                assert.equal(values.innerHTML.includes("—"),i===47);
            }
        }
    }
}
console.log("OK · 240 time windows and metric selections");
