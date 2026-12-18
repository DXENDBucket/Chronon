import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import wide143_report as report
from wide143_report import d


class Layout(unittest.TestCase):
    def test_layer_and_height(self):
        self.assertEqual([d.plan(c) for c in d.JOBS.values()],
                         [("refill",98304,121,1033),("refill",155648,121,1033)])
        for config in ((0,2,-58),(98303,2,-58),(157696,2,-58),(155648,1,-58),(155648,2,5)):
            with self.assertRaises(ValueError):
                d.plan(config)

    def test_order(self):
        # Independently assemble BlockPos from the flat index, including negative Y.
        h=1
        for i in range(155648):
            p=((i%32)<<39)|((i//32%64)<<13)|((5*(i//2048)-58)&4095)
            h=(961*h+32*p)&((1<<64)-1)
            if i+1 in (2048,98304,155648):
                self.assertEqual(d.order(i+1)&((1<<64)-1),h)
        self.assertEqual(d.order(0),1)

    def test_compile_inputs(self):
        def inspect(folder,mod,java,hooks):
            return {p.name:p.read_text(encoding="utf8") for p in java}
        for config in d.JOBS.values():
            with tempfile.TemporaryDirectory() as path,patch.object(d.ref,"jar",inspect):
                files=d.build(Path(path),None,d.bench(config,"C"))
                self.assertIn("Wide143.ticking",files["Term95.java"])
                self.assertIn("Wide143.index(p)",files["Phase103.java"])
                self.assertIn("WIDTH="+str(config[0])+";",files["Phase103.java"])
                self.assertIn("CX=4,CZ=8",files["Wide143.java"])
                self.assertIn("getY()==320",files["Flow83.java"])
                for name in ("Fuse97.java","Writes107.java","Cut128.java"):
                    self.assertIn("Wide143.contains(",files[name])


class Encodes(unittest.TestCase):
    def setUp(self):
        self.enc=[dict(step=0,x=i%4,z=i//4,inside=1,begin_ns=10*i,end_ns=10*i+7) for i in range(32)]
        self.row=dict(step=0,size=98304,begin_ns=0,wall_ns=320,encodes=32,encode_ns=224,
                      learned=32,repeated=98304-32,target_issued=32,target_done=32,
                      issued=71,completed=71,pending=0)
        self.pauses=[dict(begin_lo=300,begin_hi=321,end_lo=324,end_hi=325)]

    def verify(self):
        report.overlay([self.row],self.enc,self.pauses)

    def test_dictionary(self):
        self.assertEqual(report.keys(511,128,64),(4*64,3))
        self.assertEqual(report.keys(512,128,64),(4*64,3))
        self.assertEqual(report.keys(1024,128,64),(3*64,3))
        self.assertEqual(report.keys(1032,128,64),(2*64,1))
        self.verify()
        self.assertEqual((self.row["possible"],self.row["overlap"]),(1,0))
        self.row["repeated"]+=1
        with self.assertRaisesRegex(ValueError,"encoded stacks"):
            self.verify()

    def test_positions(self):
        for z in (8,-1,3):
            self.enc[-1]["z"]=z
            with self.assertRaises(ValueError):
                self.verify()

    def test_clock_overlap(self):
        self.enc[-1]["begin_ns"]-=4
        self.row["encode_ns"]+=4
        with self.assertRaisesRegex(ValueError,"encode"):
            self.verify()

    def test_writes(self):
        for key in ("target_issued","target_done","completed","encode_ns"):
            self.row[key]-=1
            with self.assertRaises(ValueError):
                self.verify()
            self.row[key]+=1


class Production(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job,cls.config=list(d.JOBS.items())[-1]
        path=d.EXP/"runs"/(cls.job+"-ticks.csv.gz")
        cls.raw=d.batch.h.host.records(path)
        cls.rows=list(d.annotate(cls.raw,cls.config))

    def test_incomplete_extension(self):
        for k,key in ((0,"ticking"),(9,"dirty"),(16,"order"),(512,"added"),(1032,"made")):
            with self.subTest(step=k,key=key):
                bad=list(self.raw)
                bad[k]={**bad[k],key:bad[k][key]-1}
                with self.assertRaises(ValueError):
                    list(d.annotate(bad,self.config))

    def test_refill_and_finish(self):
        stats=report.capacity(self.job,self.config,self.rows)
        self.assertEqual(stats["completed"],110*self.config[0])
        self.assertEqual(sum(r["made"] for r in self.rows),128*self.config[0])
        self.assertEqual(sum(r["added"] for r in self.rows),64*self.config[0])
        self.assertEqual(sum(r["ticking"] for r in self.rows),1033*32)
        for k in (504,512,520,1016,1024):
            bad=list(self.rows)
            bad[k]={**bad[k],"cycled":self.config[0]-bad[k]["cycled"]}
            with self.assertRaisesRegex(ValueError,"reuse"):
                report.capacity(self.job,self.config,bad)


if __name__=="__main__":
    unittest.main()
