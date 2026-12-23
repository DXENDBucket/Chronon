import unittest
from admission318_report import chain

def record(name,time,poll,b=0):
    return dict(event=name,ns=time,a=poll,b=b,c=7,x=2,step=662)

class AdmissionTest(unittest.TestCase):
    def setUp(self):
        self.events=[record("posted",3,42,15),record("qOffer",4,10),record("qAdded",5,10,1),
                     record("qHead",50,11),record("qGate",51,11,1),record("qTake",52,11),
                     record("qRun",53,11),record("runPacket",54,42,15)]

    def test_rejected_then_accepted(self):
        self.events[3:3]=[record("qHead",8,10),record("qGate",9,10)]
        self.assertEqual(chain(self.events)["refused"],1)

    def test_head_without_test_is_only_allowed_inside_managed_block(self):
        self.events.pop(4)
        with self.assertRaises(ValueError):chain(self.events)
        self.events[3]["b"]=1
        self.assertEqual(chain(self.events)["depth"],1)

    def test_publish_race(self):
        self.events[2]["ns"]=55
        self.assertGreater(chain(self.events)["added"],chain(self.events)["main"])

    def test_wrong_click(self):
        self.events[-1]["b"]=16
        with self.assertRaises(ValueError):chain(self.events)

    def test_missing_execution(self):
        self.events.pop(-2)
        with self.assertRaises(ValueError):chain(self.events)

    def test_no_removal_from_another_poll(self):
        self.events[5]["a"]=12
        with self.assertRaises(ValueError):chain(self.events)

if __name__=="__main__":unittest.main()
