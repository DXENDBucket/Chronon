import itertools
import unittest

from lanes_bound import earliest


def simulate(jobs,order):
    done=[0]*len(jobs)
    now=0
    for i in order:
        r,c,_=jobs[i]
        now=max(now,r)+c
        done[i]=now
    now=0
    for i,(_,_,w) in enumerate(jobs):
        now=max(now,done[i])+w
        yield now


class Bounds(unittest.TestCase):
    def test_every_prefix_vs_all_orders(self):
        for releases in itertools.combinations_with_replacement(range(3),3):
            for costs in itertools.product(range(3),repeat=6):
                jobs=list(zip(releases,costs[:3],costs[3:]))
                outputs=[list(simulate(jobs,order)) for order in itertools.permutations(range(3))]
                best=[min(t) for t in zip(*outputs)]
                self.assertEqual(list(earliest(jobs)),best)
                self.assertTrue(all(t<=b for t,b in zip(earliest(jobs,serial=False),best)))

    def test_zero_compute_and_idle(self):
        jobs=[(3,8,2),(3,0,1),(4,6,1),(30,1,1)]
        self.assertEqual(list(earliest(jobs)),[13,14,18,32])
        self.assertEqual(list(earliest(jobs,serial=False)),[13,14,15,32])
        self.assertEqual(list(earliest([])),[])

    def test_invalid(self):
        for data in [[(1,0,0),(0,1,0)],[(-1,1,1)],[(0,-1,2)],[(1,1,-1)]]:
            with self.assertRaises(ValueError):
                list(earliest(data))


if __name__=="__main__":
    unittest.main()
