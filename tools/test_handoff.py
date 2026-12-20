import unittest
from edge250_report import classify
from borrow251_report import timing
from wake252_report import waits


class HandoffTests(unittest.TestCase):
    def test_straddling_a_call_is_not_proof_of_publication(self):
        self.assertEqual(classify(10,10,10,10,11,11),"straddled")
        self.assertEqual(classify(10,10,10,10,10,11),"published")
        self.assertEqual(classify(10,11,11,11,11,11),"pre_poll")
        self.assertEqual(classify(10,10,11,11,11,11),"pre_pick")
        self.assertEqual(classify(10,10,10,11,11,10),"same")

    def test_no_world_callback_inside_borrow(self):
        v=dict(entry=100,open=20,begin=30,finish=80,normal=-1000,extra=20_000_000,route=6,arm=3)
        prior=dict(ack=10,done=90)
        nxt=dict(schedule=15,poll=50,listen=70,first_run=101)
        info=dict(next_nonempty=1)
        self.assertEqual(timing(v,prior,nxt,info,True),"ready")
        for bad in [dict(first_run=75),dict(listen=81),dict(poll=29)]:
            with self.assertRaises(ValueError):
                timing(v,prior,nxt|bad,info,True)
        with self.assertRaises(ValueError):
            timing(v,prior,nxt,info,False)

    def test_signal_timeout_and_late_publication(self):
        v=dict(arm=4,outcome=3,extra=5_000_000,normal=-100,left=4_900_000,elapsed=20_000)
        self.assertEqual(waits(v,False),"signal")
        # Timeout does not preclude a publication between return and the volatile read.
        self.assertEqual(waits(v|dict(outcome=4,elapsed=70_000),True),"timeout")
        for bad in [dict(arm=5),dict(outcome=4),dict(extra=1_000_000),dict(left=5_000_000)]:
            with self.assertRaises(ValueError):waits(v|bad,False)
        with self.assertRaises(ValueError):waits(v,True)


if __name__=="__main__":unittest.main()
