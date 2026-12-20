import unittest
import dispatch245_report as p


def trace(early=False):
    rows=[]
    def emit(ch,name,i=0,a=0,b=0,c=0):
        rows.append(f"1,{len(rows)+1},{ch},{name},{i},{a},{b},{c}")
    emit(1,"bind")
    for i in (1,2):
        emit(0,"origin",i,1,0,100+i)
        emit(1,"receive",i,i,0)
        emit(1,"add",i,32)
    emit(1,"schedule")
    emit(1,"move",1,32,45,1)
    emit(1,"move",1,45,32,1)
    for i in (2,1):
        emit(1,"poll")
        emit(1,"pick",i,32,1)
        emit(1,"ask",i)
        emit(1,"wrap",i)
        emit(1,"send")
        if not early:emit(1,"listen")
        emit(1,"run",i)
        emit(1,"reply",i)
        emit(1,"ack",i)
        if early:
            emit(1,"done",i)
            emit(1,"listen")
        emit(1,"all")
        emit(1,"schedule")
        if not early:emit(1,"done",i)
    emit(1,"poll")
    emit(1,"empty")
    emit(0,"end",2,0,0,1)
    return rows


class TestDispatch(unittest.TestCase):
    def test_early(self):
        for early in (False,True):
            jobs,_,batches=p.parse(trace(early))
            self.assertEqual([v["batch"] for v in jobs.values()],[2,1])
            self.assertEqual(jobs[1]["moves"],2)
            self.assertEqual(batches[0]["listen"]>batches[0]["ack"],early)

    def test_identity(self):
        for edge,other,msg in (("pick,2","pick,1","FIFO"),("ask,2","ask,1","batch order"),
                               ("move,1,45,32","move,1,45,31","priority"),
                               ("pick,2,32,1","pick,2,32,2","incomplete")):
            with self.assertRaisesRegex(Exception,msg):
                p.parse([line.replace(edge,other) for line in trace()])

    def test_missing_event(self):
        for evt in ("listen","ack","schedule","empty","done","reply","end","send"):
            with self.assertRaises(Exception,msg=evt):
                p.parse([line for line in trace() if ","+evt+"," not in line])

    def test_negative(self):
        self.assertEqual(p.key(-1,0),2**32-1)
        self.assertEqual(p.key(-1,-1),-1)


if __name__=="__main__":
    unittest.main()
