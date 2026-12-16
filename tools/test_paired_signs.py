"""Independent checks of exact randomization and interval completion."""
from fractions import Fraction
from itertools import product
import unittest

from paired_signs import bounds,tail


def enumerate_signs(blocks):
    observed=abs(sum(blocks))
    return Fraction(sum(abs(sum(d*s for d,s in zip(blocks,signs)))>=observed
                        for signs in product((-1,1),repeat=len(blocks))),2**len(blocks))


class SignTest(unittest.TestCase):
    def test_signed_sums_and_ties(self):
        for xs in product(range(-2,3),repeat=4):
            self.assertEqual(tail(xs),enumerate_signs(xs))
        self.assertEqual(tail([0]*16),1)
        self.assertEqual(tail([1]*16),Fraction(1,32768))
        self.assertEqual(tail([-1]+[0]*15),1)

    def test_all_completions(self):
        # All integer boxes in [-2,2]^3. Do not use endpoint monotonicity here.
        exact={xs:enumerate_signs(xs) for xs in product(range(-2,3),repeat=3)}
        intervals=[(a,b) for a in range(-2,3) for b in range(a,3)]
        for box in product(intervals,repeat=3):
            values=[exact[xs] for xs in product(*(range(a,b+1) for a,b in box))]
            self.assertEqual(bounds(*zip(*box)),(min(values),max(values)),box)

    def test_crossing_zero(self):
        # Both endpoint probabilities are small. A mixed completion gives p=1.
        self.assertEqual(bounds([-1]*6,[1]*6),(Fraction(1,32),1))
        self.assertEqual(bounds([-4,-1,-2],[-3,-1,0]),(Fraction(1,4),Fraction(1,2)))

    def test_invalid(self):
        for values in ([],[0.25],[False]):
            with self.assertRaises(ValueError):
                tail(values)
        for lo,hi in (([],[]),([1],[0]),([1],[2,3]),([1.0],[2])):
            with self.assertRaises(ValueError):
                bounds(lo,hi)


if __name__=="__main__":
    unittest.main()
