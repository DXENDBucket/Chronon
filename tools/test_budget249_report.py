import unittest
from collections import defaultdict
import budget249_report as q


class Gate(unittest.TestCase):
    def test_credit(self):
        self.assertEqual(q.budget([(1,0)],[],2000,0),(0,0,0))
        first=[[1,1,2,0,0,0]]
        self.assertEqual(q.budget([(2,0)],first,2001,0),(0,1,0))
        self.assertEqual(first[0][-1],1)
        # The first permitted run consumes the same credit as a forced run.
        self.assertEqual(q.budget([(1,1),(1,0)],[],2001,0),(1,0,0))
        self.assertEqual(q.budget([(1,1),(1,0),(1,1)],[],2002,1),(1,1,0))
        with self.assertRaisesRegex(Exception,"unearned"):
            q.budget([(1,1),(2,0)],[],2001,0)
        with self.assertRaisesRegex(Exception,"exit"):
            q.budget([(1,0)],[],2001,0)

    def test_shapes(self):
        item=[2,44,3,2,2,1234,1]
        trace=[("ready",6,44,3,1),("save",6,44,3,0),("unload",6,44,3,1)]
        self.assertEqual(q.effects(item,6,iter(trace))["unload"],1)
        for other in (trace[::-1],[trace[0],*trace[::-1]],trace[:-1],[("ready",6,44,4,1)]):
            with self.assertRaises((ValueError,StopIteration)):
                q.effects(item,6,iter(other))
        with self.assertRaisesRegex(ValueError,"side effects"):
            q.effects(item[:5]+[124,1],6,iter(trace))

    def test_turn(self):
        j={8:dict(ch=1,batch=4,reply=22),6:dict(ch=1,batch=5,called=2,run=25)}
        b={(1,4):dict(last=2,last_reply=22,ordinal=7),(1,5):dict(first_run=25,first_step=2,ordinal=8)}
        v=dict(ch=1,step=2,prior=8,current=6,ok=1)
        self.assertEqual(q.transfer(v,j,b)["direct"],1)
        # Empty after acknowledgement then an independent wake of the same channel.
        b[1,5]["ordinal"]=9
        self.assertEqual(q.transfer(v,j,b)["wake"],1)
        self.assertEqual(q.transfer(v|dict(current=8),j,b)["other_ok"],1)
        with self.assertRaisesRegex(ValueError,"wrong successor"):
            q.transfer(v|dict(ok=0),j,b)
        j[6]["batch"]=6
        with self.assertRaisesRegex(ValueError,"wrong successor"):
            q.transfer(v,j,b)

    def test_change(self):
        t=defaultdict(list)
        q.compare(t,[[(1,1),(-1,0)]]*768,[[(1,0),(-1,1)]]*768)
        self.assertEqual(t["places"][0]["members"],0)
        self.assertEqual(t["places"][1]["same_size"],128)
        self.assertEqual(t["places"][1]["right"],"-1/-1")

    def test_epochs(self):
        v=dict(kind=0,node=3,receive=1,add=2,ask=3,run=4,epoch=0,add_epoch=1,ask_epoch=1,run_epoch=2)
        t=defaultdict(list)
        q.generations(t,"A",{3:[1,4]}, {7:v})
        self.assertEqual(t["epochs"][0]["tied"],2)
        with self.assertRaisesRegex(Exception,"holder epoch"):
            q.generations(t,"A",{3:[2,5]}, {7:v})


if __name__=="__main__":unittest.main()
