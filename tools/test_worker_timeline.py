"""Independent, integer-time oracle for the interval analysis."""
from itertools import product
import unittest

from worker_timeline import Timeline


def intervals(mask,worker):
    a=None
    for t,active in enumerate((*mask,0)):
        if active and a is None:
            a=t
        if not active and a is not None:
            yield a,t,worker
            a=None


class WorkerTest(unittest.TestCase):
    def test_all_pairs_of_five_time_masks(self):
        # Include queries wholly outside the observation period.
        for x,y in product(product((0,1),repeat=5),repeat=2):
            tl=Timeline([*intervals(x,1),*intervals(y,2)],2)
            oracle=[0]+[a+b for a,b in zip(x,y)]+[0]
            for a in range(-1,6):
                for b in range(a+1,7):
                    work=oracle[a+1:b+1]
                    self.assertEqual(tl.query(a,b),(work[0],tuple(work.count(k) for k in range(3))))

    def test_boundary_and_invalid_intervals(self):
        tl=Timeline([(0,3,0),(3,6,0),(1,3,1)],2)
        self.assertEqual(tl.query(3,8),(1,(2,3,0)))
        self.assertEqual(tl.query(0,8),(1,(2,4,2)))
        for spans in ([(2,2,0)],[(0,3,0),(2,5,0)],[(0,4,i) for i in range(3)]):
            with self.assertRaises(ValueError):
                Timeline(spans,2)
        with self.assertRaises(ValueError):
            tl.query(1,1)

    def test_length_bias(self):
        # Both start idle. Only the longer call is put in the "ever overlapped"
        # group, even though its duration was fixed without any competition.
        t=Timeline([(2,5,1)],2)
        short,long=(t.query(0,n) for n in (1,4))
        self.assertEqual(short[0],long[0])
        self.assertEqual((short[1][1],long[1][1]),(0,2))


if __name__=="__main__":
    unittest.main()
