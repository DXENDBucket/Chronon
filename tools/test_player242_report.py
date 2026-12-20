import unittest
from player242_report import overlap


class Player(unittest.TestCase):
    def setUp(self):
        self.group=[dict(player=1,px=20.5,pz=-0.5,ns=30,level=11),
                    dict(player=1,px=20.5,pz=-0.5,ns=5,level=-1),
                    dict(player=2,px=10.5,pz=-0.5,ns=0,level=-1)]
        self.t=dict(player_ns=60,park_ns=90,idle=50,span=120)
        self.stack="bph.A/aqs.a/aqv.m/"

    def test_scope(self):
        self.assertEqual(overlap(self.group,self.t,2,self.stack)[1:],(35,30))
        self.assertEqual(overlap([],self.t,0,None),({},0,0))

    def test_inconsistent_ranges(self):
        for delta,msg in ((dict(idle=60),"player nested"),(dict(span=60),"overlap bound")):
            with self.assertRaisesRegex(Exception,msg):
                overlap(self.group,self.t|delta,2,self.stack)

    def test_identity(self):
        with self.assertRaisesRegex(Exception,"player caller"):
            overlap(self.group,self.t,2,"bph.A/")
        with self.assertRaisesRegex(Exception,"positions"):
            overlap(self.group,self.t,1,self.stack)
        self.group[1]["px"]=-1.0
        with self.assertRaisesRegex(Exception,"different entry"):
            overlap(self.group,self.t,2,self.stack)


if __name__=="__main__":
    unittest.main()
