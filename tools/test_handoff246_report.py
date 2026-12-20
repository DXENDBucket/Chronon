import unittest
from collections import defaultdict
import handoff246_report as h


def trace(**changes):
    fields="feedback early margin already joined miss early_ok margin_ok already_ok joined_ok miss_ok checks ok spin_ns max_ns lost"
    rows=[dict(step=i+1,**dict.fromkeys(fields.split(),0)) for i in range(1536)]
    rows[128].update(feedback=3,early=1,joined=1,miss=1,miss_ok=1,checks=5,ok=3)
    rows[128].update(changes)
    return rows


class Gate(unittest.TestCase):
    def test_race(self):
        table=defaultdict(list)
        h.gates(table,"0BRM",trace())
        self.assertEqual(table["gates"][1]["engaged"],1)
        self.assertEqual(table["gates"][1]["joined_ok"],0)
        # Threshold is not a hard upper bound on elapsed time.
        h.gates(table,"0ARM",trace(spin_ns=71200,max_ns=71200))

    def test_invalid(self):
        for diff in (dict(step=128),dict(feedback=2),dict(margin_ok=1),dict(checks=2),
                     dict(spin_ns=1),dict(ok=0),dict(lost=1),dict(max_ns=2)):
            with self.assertRaises(Exception,msg=diff):
                h.gates(defaultdict(list),"0BRM",trace(**diff))

    def test_truncated(self):
        with self.assertRaises(Exception):
            h.gates(defaultdict(list),"0ARM",trace()[:-1])

    def test_cross_arms(self):
        with self.assertRaisesRegex(Exception,"pairing"):
            h.pairs(defaultdict(list),["1BRM","1AHM"])


if __name__=="__main__":unittest.main()
