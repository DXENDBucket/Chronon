from pathlib import Path
import shutil
import subprocess
import unittest
import readiness_view as v


class View(unittest.TestCase):
    def test_source(self):
        self.assertEqual(v.render(),v.PAGE.read_bytes())
        for name,job in v.payload().items():
            self.assertEqual(len(job["tasks"]),{"0RM":2,"1RM":3,"0HM":0}[name])
            self.assertTrue(all(0<=t[0]<=550_000 for t in job["rows"]))
            self.assertTrue(all(len(t)==(7 if i<768 else 5) for i,t in enumerate(job["rows"])))

    @unittest.skipUnless(shutil.which("node"),"Node.js optional")
    def test_actions(self):
        script=Path(v.PAGE).read_text(encoding="utf8").split("<script>")[1].split("</script>")[0]
        test="""
const assert=require("node:assert/strict");
const window={addEventListener(){}};
const nodes={cursor:{value:768},plot:{clientWidth:960,clientHeight:200,getContext(){
    return {scale(){},fillRect(){}};}}};
const jobs=["0RM","1RM","0HM"].map(job=>({dataset:{job},setAttribute(){}}));
const document={getElementById:id=>nodes[id]??={},querySelectorAll:s=>s==="[data-job]"?jobs:[]};
""" +script+"""
assert.match(nodes.timeline.innerHTML,/77604/);
nodes.last.onclick();assert.equal(nodes.cursor.value,1016);
assert.match(nodes.times.innerHTML,/未计时/);
jobs[1].onclick();nodes.last.onclick();assert.equal(nodes.cursor.value,1011);
nodes.plot.onclick({offsetX:0});assert.equal(nodes.cursor.value,1);
jobs[2].onclick();assert.ok(nodes.last.disabled);
"""
        subprocess.run(["node","-"],input=test.encode("utf8"),check=True)


if __name__=="__main__":unittest.main()
