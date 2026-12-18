import unittest
from delivery_chart import overlap


def pause(a,b,jitter):
    return dict(begin_lo=a,begin_hi=a+jitter,end_lo=b,end_hi=b+jitter)


class Bounds(unittest.TestCase):
    def test_bracket(self):
        pauses=[pause(7,21,3)]
        self.assertEqual(overlap(10,27,pauses),(11,14))
        self.assertEqual(overlap(5,9,pauses),(0,2))
        self.assertEqual(overlap(24,25,pauses),(0,0))

    def test_union_short_pauses(self):
        pauses=[pause(8,10,5),pause(2,6,5)]
        self.assertEqual(overlap(1,18,pauses),(0,13))
        self.assertEqual(overlap(8,13,pauses),(0,5))


if __name__=="__main__":
    unittest.main()
