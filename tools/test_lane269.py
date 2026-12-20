"""The target must already be queued behind this specific generation batch."""
import unittest
from lane269_report import prior,validate,amount,breakdown


def turn(**overrides):
    item=dict(id=7,port=1,batch=9,size=1,origin=11,added=12,poll=20,ask=21,
              run=22,enter=23,reply=24,all=25)
    item.update(overrides)
    return item


class LaneTests(unittest.TestCase):
    def test_intersect_the_actual_queued_interval(self):
        target=turn()
        other=turn(id=6,batch=8,origin=1,added=2,poll=3,ask=4,run=5,enter=6,reply=18,all=19)
        validate([other,target])
        self.assertEqual(prior(target,other,(9,22),(8,17)),5)
        self.assertEqual(prior(target,other,(14,16),(8,17)),2)
        self.assertEqual(prior(target,other,(9,22),(7,12)),0)
        for change in (dict(port=2),dict(batch=9),dict(batch=10)):
            self.assertEqual(prior(target,other|change,(9,22),(8,17)),0)
        self.assertEqual(amount((10,20),(20,30)),0)

    def test_reject_partial_batches_and_out_of_order_data(self):
        validate([turn(size=2),turn(id=8,size=2)])
        for sample in ([turn(),turn()],[turn(reply=0)],[turn(size=2)],
                       [turn(),turn(id=9,batch=10)],[turn(size=2),turn(id=8,size=2,all=26)]):
            with self.assertRaises(ValueError):validate(sample)

    def test_clip_wait_at_both_ends(self):
        data=[dict(request=5,enter=10,exit=12,returned=16)]
        scan=dict(begin=4,end=18)
        self.assertEqual(breakdown(8,14,scan,data),
            dict(queue=2,service=2,wake=2,other_build=0,outside_build=0))
        self.assertEqual(breakdown(2,20,scan,data),
            dict(queue=5,service=2,wake=4,other_build=3,outside_build=4))
        with self.assertRaises(ValueError):breakdown(8,14,scan,data*2)

    def test_empty_poll_is_not_a_predecessor(self):
        # Even with a skipped poll ID, only work visibly in flight after insertion can count.
        old=turn(batch=6,enter=6,reply=11)
        self.assertEqual(prior(turn(),old,(0,30),(6,11)),0)


if __name__=="__main__":unittest.main()
