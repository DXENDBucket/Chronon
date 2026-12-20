"""Fail on incomplete storage windows, unknown overlap, wrong controls and lost attempts."""
import copy
import unittest

from contact280_report import POINTS,first
from flight283_report import FAMILIES,PAIRS,d
from reopen284_runs import JOBS


class ContactTests(unittest.TestCase):
    def test_deadline(self):
        row=dict(zip(POINTS,[1,2,3,4,5,6]),status="use")
        for idx,k in enumerate(POINTS):
            trial=row.copy()
            for key in POINTS[idx:]:trial[key]+=250_000_000
            self.assertEqual(first(trial,250),k)
        row["effect"]=250_000_000
        self.assertEqual(first(row,250),"built")
        for status in ("reach","awaiting"):
            row.update(effect=-1,status=status)
            self.assertEqual(first(row,250),status)
            self.assertEqual(first(row,0),"publish")

    def test_matrix(self):
        self.assertEqual([p for group in FAMILIES.values() for p in group],PAIRS)
        self.assertEqual(len(set(d.JOBS)),10)
        self.assertEqual(set(d.JOBS),{j for pair in PAIRS for j in pair})
        self.assertEqual([d.depth(j) for j in d.JOBS],[1,32,32,1,1,32,32,1,0,0])
        self.assertEqual([d.layer(j) for j in d.JOBS],[True]*6+[False]*3+[True])
        self.assertEqual({n for n,j in JOBS.values()},{283})
        self.assertEqual({j for n,j in JOBS.values()},set(PAIRS[0]+PAIRS[3]))

    def test_all_reads_or_failure(self):
        for j in ("0BM","1BM"):
            width=d.depth(j)
            good=[dict(rx=x,rz=z,width=width,peak=width,before=0,after=0,issued=1024,
                       done=1024,elapsed=1,failed=0,bits=0) for x,z in sorted(d.REMOTE)]
            d.validate(good,j)
            for key,value in dict(before=1,after=1,issued=1023,done=1023,failed=1,bits=1,
                                  width=33-width,peak=0,elapsed=0).items():
                bad=copy.deepcopy(good)
                bad[-1][key]=value
                with self.subTest(key=key),self.assertRaises(ValueError):d.validate(bad,j)
            for bad in (good[:-1],good+[good[-1]],good[:1]+good[:-1]):
                with self.assertRaises(ValueError):d.validate(bad,j)

    def test_zero_known_writes_is_not_enough(self):
        # An unapproved spawn-region scan must remain depth one, even with no recorded writes.
        good=[dict(rx=x,rz=z,width=32,peak=32,before=0,after=0,issued=1024,
                   done=1024,elapsed=1,failed=0,bits=0) for x,z in sorted(d.REMOTE)]
        spawn=good[0]|{"rx":0}
        with self.assertRaises(ValueError):d.validate(good+[spawn],"1BM")
        d.validate(good+[spawn|dict(width=1,peak=1)],"1BM")


if __name__=="__main__":unittest.main()
