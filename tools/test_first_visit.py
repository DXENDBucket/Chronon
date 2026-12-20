"""Mutation checks for the first-visit joins, receipt clock and non-overlapping waits."""
import unittest
import barrier258_report as barrier
import fixed257_report as replay
from inside260_report import blending_wait
import scout256_report as forecast
import visit255_report as visit


class ArrivalTests(unittest.TestCase):
    def test_half_open_pause_overlap(self):
        self.assertEqual(visit.intersection(10,20,[(0,10),(10,11),(13,16),(19,25)]),5)

    def test_matching_refuses_drops_and_bad_clocks(self):
        send=[dict(ns=10,epoch=1),dict(ns=20,epoch=2_000_001)]
        receive=[dict(epoch=2),dict(epoch=2_100_000)]
        self.assertEqual(visit.link(send,receive),dict(zip([10,20],receive)))
        self.assertEqual(visit.link(send,receive[1:]),{})
        self.assertEqual(visit.link(send,receive[::-1]),{})

    def test_wrong_and_turn_back(self):
        self.assertEqual(forecast.leases("B"),[])
        self.assertEqual(forecast.leases("P")[:3],[(113,"grant",32),(129,"grant",64),(131,"drop",32)])
        self.assertEqual([v for v in forecast.leases("W") if v[2]>224],
              [(161,"grant",256),(179,"drop",256),(225,"grant",288),(243,"drop",288)])

    def test_commit_is_not_equivalent_to_schedule(self):
        script="12 east test\n35 repair test\n"
        log=["LIVE pipes=232,0","FIXED east 224 236 236","LIVE pipes=256,0","FIXED repair 224 259 259"]
        self.assertEqual(replay.fixed(log,script),(224,dict(east=236,repair=259)))
        for changed in ("FIXED east 224 237 237","FIXED east 224 236 237","FIXED east 216 228 228"):
            with self.subTest(changed=changed),self.assertRaises(ValueError):
                replay.fixed([log[0],changed,*log[2:]],script)
        with self.assertRaises(ValueError):replay.fixed(log[1:],script)

    def test_unrelated_join_is_not_a_blending_wait(self):
        path="WAITING|park|java.util.concurrent.CompletableFuture.join|dwl.a|dwj.b|arb.a|eaa.a|dwb.e|dwc.a"
        self.assertTrue(blending_wait(path))
        self.assertFalse(blending_wait(path.replace("eaa.a","other")))
        self.assertFalse(blending_wait(path.replace("WAITING","RUNNABLE")))

    def test_wait_not_confused_with_queue_delay(self):
        events=[dict(event=k,ns=t,b=11) for t,k in
                enumerate(("enqueue","run","dependency","resume","enqueue","run","done"))]
        events[2].update(b=2,c=(37<<32)|0xfffffffe)
        turns=list(barrier.intervals(events))
        self.assertEqual((turns[2]["x"],turns[2]["z"],turns[2]["stage"]),(37,-2,2))
        self.assertEqual(sum(v["elapsed"] for v in turns),6)
        for sequence in (events[:-1],events[:3]+events[4:],events[:2]+events[3:]):
            with self.assertRaises(ValueError):list(barrier.intervals(sequence))


if __name__=="__main__":unittest.main()
