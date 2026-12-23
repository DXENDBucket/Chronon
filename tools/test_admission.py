import unittest
from admission318_report import chain
from beyond_admission import check_arrivals,rows,ROOT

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

class AttributionTest(unittest.TestCase):
    def setUp(self):
        self.click=rows(318,"service")[0]
        self.witness=next(r for r in rows(318,"blind") if r["task"]==self.click["task"])

    def test_same_task_must_have_same_visit(self):
        self.assertEqual(check_arrivals([self.click],[self.witness]),1)
        self.witness["visit"]="142"
        with self.assertRaises(ValueError):check_arrivals([self.click],[self.witness])

    def test_no_silent_poll(self):
        self.click["remaining_polls"]="1"
        with self.assertRaises(ValueError):check_arrivals([self.click],[self.witness])

    def test_walk_clock_in_report(self):
        report=(ROOT/"experiments/320/README.md").read_text(encoding="utf8")
        clicks=rows(320,"click")
        for key in ("tickEnd","wait","added","head","main","waitEnd"):
            times=[]
            for c in clicks:
                origin=int(c["posted"]) if key in ("added","head","main") else 0
                times.append(f'{(int(c[key])-origin)/1e6:.4f}'.replace("-","−"))
            self.assertIn("|"+"|".join(times)+"|",report)

    def test_total_cost_not_just_overlap(self):
        self.witness["full_unload"]=self.click["overlap"]
        with self.assertRaises(ValueError):check_arrivals([self.click],[self.witness])

if __name__=="__main__":unittest.main()
