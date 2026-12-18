import itertools
import unittest
import migration148_report as r


def brute(seq):
    states={(0,0,0)}
    for x,force in seq:
        states={(p,w+(p!=a),y+(p!=x)) for a,w,y in states for p in range(3) if not force or p==x}
    points={(w,y) for _,w,y in states}
    return sorted((w,y) for w,y in points if not any(
        a<=w and b<=y and (a,b)!=(w,y) for a,b in points))


class Migration(unittest.TestCase):
    def test_even_granting_offline_unrequested_values(self):
        options=list(itertools.product(range(3),(False,True)))
        for seq in itertools.product(options,repeat=4):
            expected=brute(seq)
            self.assertEqual(list(r.frontier(seq)),expected)
            for m in (1,2,3):
                opt=min(m*w+y for w,y in expected)
                w,y=r.online(seq,m)
                self.assertLessEqual(m*w+y,3*opt)
                self.assertGreaterEqual(m*w+y,opt)

    def test_barrier(self):
        self.assertEqual(r.step((1,{0:2}),(1,True),2),((1,{}),0,0))
        self.assertEqual(r.step((1,{0:2}),(2,True),2),((2,{}),1,0))
        self.assertEqual(r.online([(1,False)]*5+[(0,True)],3),(0,5))
        self.assertEqual(r.online([(1,False)]*6+[(0,True)],3),(2,5))

    def test_no_read(self):
        self.assertEqual(r.online([],1),(0,0))
        self.assertEqual(list(r.frontier([])),[(0,0)])

    def test_input_frontier(self):
        case=r.overlay.d.EXP/"runs/Cwhole.txt"
        rows=list(r.trace(case.read_text(encoding="ascii").splitlines()))
        seq=list(r.requests(e for e in rows if e["group"]==0))
        self.assertEqual(sum(force for _,force in seq),19)
        self.assertEqual(sum(not force for _,force in seq),28)
        self.assertEqual(list(r.frontier(seq)),[(8,8),(9,6),(10,4),(11,2),(13,0)])

    def test_transition(self):
        self.assertGreater(r.verify_bound(2)["states"],1)


if __name__=="__main__":
    unittest.main()
