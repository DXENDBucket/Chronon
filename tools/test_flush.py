"""Exercise replay boundaries without a game, event loop or local world."""
import unittest
from phase313_report import join
from flush314_report import edges
from rush316_report import SCHEDULE,trigger,overlap
from progress310_report import retain


class Phases(unittest.TestCase):
    def setUp(self):
        def service(step,ns,extra=0):
            return dict(job="A",player="away",step=step,ns=ns,extra=extra,duration=2)
        self.passes=[service(767,10),service(768,13,1),service(768,20),
                     service(768,23,1),service(769,31),service(769,35)]
        self.frames=[]
        self.batches=[]
        self.trace=[]
        for i,(s,k) in enumerate([(14,1),(21,0),(24,1)],1):
            self.frames.append(dict(job="A",serial=i,sent=s,epoch=100+s,visit=1,x=32,step=768))
            self.batches.append(dict(job="A",id=i,sent=90+s,step=768,x=32,extra=k,
                                     application=100+s,roundtrip=20))
            self.trace.append(dict(job="A",id=i,step=768,x=32,extra=k,wire=6,wall=10,handoff=4))

    def hits(self):return list(join(314,self.passes,self.frames,self.batches,self.trace))

    def test_repeated_coordinates_and_duplicate_tick(self):
        values=self.hits()
        self.assertEqual([(v["phase"],v["gap"]) for v in values],[("before",6),("inside",-1),("after",7)])
        self.assertEqual(values[0]["relative"],0)
        self.assertEqual(values[2]["reply_gap"],13)

    def test_disabled_trace_is_unknown(self):
        self.trace=[]
        self.assertTrue(all(r["wire"]==r["relative"]=="" for r in self.hits()))

    def test_identity(self):
        self.trace[1]["x"]=64
        with self.assertRaises(ValueError):self.hits()

    def test_no_reuse(self):
        self.frames[1]["serial"]=1
        with self.assertRaises(ValueError):self.hits()

    def test_not_in_service(self):
        self.frames[1]["sent"]=19
        with self.assertRaises(ValueError):self.hits()

    def test_no_reassignment_to_later_visit(self):
        self.passes.pop(3)
        with self.assertRaises(ValueError):self.hits()


class BufferOrder(unittest.TestCase):
    def setUp(self):
        self.events=[]
        for n in (1,-1,2,-2):
            self.events.extend([dict(event="netWrite",x=n,ns=len(self.events)),
                                dict(event="buffered",x=n,ns=1+len(self.events),b=len(self.events)+1,c=30)])
        self.events.append(dict(event="flushEdge",x=1,a=2,b=7,c=60,ns=8))

    def test_one_edge_covers_two_centres(self):
        w,q,f=edges(self.events,2,True)
        self.assertIs(f[1],f[2])
        self.assertLess(q[-1]["ns"],w[2]["ns"])

    def test_cannot_cover_future_entry(self):
        self.events[-1]["ns"]=3
        with self.assertRaises(ValueError):edges(self.events,2,True)

    def test_missing_finish(self):
        self.events.pop(-2)
        with self.assertRaises(ValueError):edges(self.events,2,True)

    def test_reordered_write(self):
        self.events[0],self.events[2]=self.events[2],self.events[0]
        with self.assertRaises(ValueError):edges(self.events,2,True)

    def test_stale_flush(self):
        self.events.append(self.events[-1])
        with self.assertRaises(ValueError):edges(self.events,2,True)

    def test_unflushed_suffix(self):
        self.events[-1]["a"]=1
        with self.assertRaises(ValueError):edges(self.events,2,True)

    def test_unexpected_trace(self):
        with self.assertRaises(ValueError):edges(self.events,2,False)


class PositionRing(unittest.TestCase):
    def test_coincident_slot(self):
        self.assertEqual(retain(330,266,84,73),73)
        self.assertEqual(retain(330,267,85,73),85)

    def test_actual_client_can_be_ahead(self):
        self.assertEqual(retain(329,226,74,73),73)
        with self.assertRaises(ValueError):retain(329,330,74,73)


class Challenge(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(overlap(50,45,44),39)
        self.assertEqual(overlap(50,25,22),0)
        with self.assertRaises(ValueError):overlap(50,50,51)

    def test_predetermined(self):
        self.assertEqual(len(SCHEDULE),28)
        self.assertEqual([i for i,z in SCHEDULE.items() if z==5],[141,142,143,144,149,150,151])
        self.assertEqual([i for i,z in SCHEDULE.items() if z==7],[205,206,207,208,213,214,215])

    def test_mismatch_repeat_and_return(self):
        seen=set()
        def try_once(i,x,y=32,ok=True):
            return trigger(dict(visit=i,x=x,location=y,accepted=ok),seen)
        self.assertEqual(try_once(141,64),0)
        self.assertEqual(try_once(141,32,ok=False),0)
        self.assertEqual(try_once(141,32),5)
        self.assertEqual(try_once(141,32),0)
        self.assertEqual(try_once(173,32),0)
        self.assertEqual(try_once(205,32),7)

    def test_never_borrow_a_later_visit(self):
        seen=set()
        self.assertEqual(trigger(dict(visit=145,x=32,location=32,accepted=1),seen),0)
        self.assertFalse(seen)


if __name__=="__main__":unittest.main()
