"""Checks for overlapping publication, change of clock and incomplete unload intervals."""
import unittest
from service328_report import ordered,evidence

class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.e=dict(pick=7,send=9,offer=10,added=13,head=19,take=21,run=22,listen=16,all=23,
            empty=5,previous=5,mainBefore=7,mainAfter=9,depth=0,allow=1,gate=20,left=0,sites=17,
            ch=1,denied=3,denyExtra=2,denyNormal=0,denyRead=2,denyChoice=1,gateClock=17,
            lastExtra=21,lastNormal=15,lastSelection=1,passed=18,normal=4,switched=6,extra=14,
            selection=1,step=8,runStep=9,lastMain=15,update=12)
        self.w=[(11,15,dict(refused=300,unload=10,frame=1)),(16,18,dict(refused=20,unload=7,frame=2))]
    def stats(self,**changes):
        e=dict(self.e,**changes)
        ordered(e)
        return evidence(e,self.w,[15,18])
    def test_actual_gate(self):
        self.assertEqual(self.stats()["split"],1)
        for change in (dict(lastSelection=0),dict(denyRead=1),dict(gateClock=21),dict(allow=0),
                       dict(head=9),dict(take=23),dict(depth=1),dict(left=1),dict(mainAfter=6)):
            with self.assertRaises(ValueError):self.stats(**change)
    def test_incomplete(self):
        s=self.stats()
        self.assertEqual((s["scan"],s["failed"],s["unloaded"],s["partial"]),(4,20,7,1))
        self.assertEqual(s["spans"],"1/11/15 2/16/18")
    def test_nested(self):
        s=self.stats(depth=1,gate=0,allow=-1)
        self.assertEqual((s["lower"],s["upper"],s["cross"],s["regular"]),(6,9,1,1))
    def test_concurrent(self):
        s=self.stats(added=21,listen=23)
        self.assertEqual((s["lower"],s["upper"],s["scan"],s["partial"]),(0,9,0,0))
    def test_only_strict_order(self):
        for change in (dict(previous=6),dict(normal=6),dict(extra=13),dict(switched=10),
                       dict(selection=0),dict(previous=14)):
            self.assertFalse(self.stats(**change)["split"])
        self.assertTrue(self.stats(previous=14)["prior"])
        self.assertFalse(self.stats(previous=13)["prior"])
    def test_stamp_and_duration_are_distinct(self):
        self.assertEqual(self.stats(runStep=8)["scan"],4)
        self.assertEqual(self.stats(runStep=8)["cross"],0)

if __name__=="__main__":unittest.main()
