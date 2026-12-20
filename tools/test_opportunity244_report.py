from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import opportunity244_report as p


class Opportunity(unittest.TestCase):
    def test_projection(self):
        observations=set()
        signatures=set()
        for mode in p.MODES:
            trace=list(p.witness(mode,128))
            observations.add(tuple((q["posted_full"],q["wrapped_full"],q["remaining_full"]) for q in trace))
            signatures.add(tuple(tuple(q[k] for k in ("inbox","wrong","resident","unacked","poll_queued",
                                                      "pop","capped","moves","same_level")) for q in trace))
        self.assertEqual(observations,{((0,0,1),)*128})
        self.assertEqual(len(signatures),len(p.MODES))

    def test_no_move_control(self):
        q=p.Queue()
        q.add(1,"f","F")
        q.add(1,"q","Q1")
        self.assertEqual(q.choose(),("F",))
        self.assertEqual(next(p.witness("rotation",1))["selected"],"Q1")

    def test_arrival_at_existing_key(self):
        q=p.Queue()
        q.add(0,"x","later")
        q.add(1,"x","earlier")
        q.add(1,"y","other")
        q.move("x",0,1)
        self.assertEqual(q.choose(),("earlier","later"))
        q.ack("later")
        with self.assertRaisesRegex(Exception,"unfinished batch"):q.choose()
        q.ack("earlier")
        self.assertEqual(q.choose(),("other",))

    def test_cap(self):
        q=p.Queue()
        q.add(1,"x","item")
        self.assertEqual(q.choose(False),())
        self.assertEqual(q.choose(),("item",))

    def test_overlapping_claims(self):
        rows=list(p.cuts({1:{1,2},2:{1,2},3:{2}},{1,2}))
        self.assertEqual([r["zero"] for r in rows],[0,0,1,3])

    def test_first_failure(self):
        rows=["641,1,acq,3,1,0,0,9,1,0","641,2,fail,3,1,0,0,1,0,1",
              "641,3,rel,3,1,0,0,9,0,0","641,4,polls,3,1,0,0,21,0,0"]
        failed={}
        self.assertEqual(list(p.scan(rows,failed)),rows)
        self.assertEqual(failed,{(641,3):(1,(9,),21)})
        with self.assertRaisesRegex(Exception,"first failure set"):
            list(p.scan(rows[1:],{}))

    def test_archive(self):
        base=Path(__file__).resolve().parents[1]
        src=base/"experiments/244"
        (base/".local").mkdir(exist_ok=True)
        with TemporaryDirectory(dir=base/".local") as tmp:
            out=Path(tmp)
            p.report(src,out)
            self.assertEqual({f.name:f.read_bytes() for f in out.iterdir()},
                             {f.name:f.read_bytes() for f in src.glob("*.csv")})


if __name__=="__main__":unittest.main()
