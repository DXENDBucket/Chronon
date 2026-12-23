"""Counterexamples for FULL ownership, completion, and priority-history attribution."""
import unittest
from collections import defaultdict
from reply325_report import classify,blocking,channel

class ReplyTest(unittest.TestCase):
    def setUp(self):
        self.w=dict(task=7,seq=2,source=6,x=8,z=-1,returned=10,cancel=11,resumed=12,
                    start_ns=10,span_ns=31,until_continuation_ns=27,submit_to_run_ns=3)
        self.work={9:dict(source=6,start_ns=1)}
        def row(k,ns,code=0,work=0):
            return dict(event=k,task=7,seq=2,fid=100,node=6,ns=ns,result=code,work=work)
        self.row=row
        self.slot=[row("slot",3),row("wait",12),row("retire",30,1),row("answer",38,2),row("drop",39,1)]
        self.direct=[row("handle",3,0,9),row("wait",12),row("answer",38,1)]

    def run_case(self,events):
        return classify(events,self.w,self.work)["origin"]

    def test_direct(self):self.assertEqual(self.run_case(self.direct),"handle")

    def test_drop(self):
        self.assertEqual(self.run_case(self.slot),"downgrade")
        self.slot[2]["result"]=2
        self.assertEqual(self.run_case(self.slot),"recheck")

    def test_successful_slot(self):
        events=self.slot[:2]+[self.row("answer",38,1),self.row("publish",39,1,9)]
        self.assertEqual(self.run_case(events),"published")

    def test_fid(self):
        self.direct[-1]["fid"]=101
        with self.assertRaises(ValueError):self.run_case(self.direct)

    def test_failure_lost_race(self):
        self.slot[-1]["result"]=0
        with self.assertRaises(ValueError):self.run_case(self.slot)

    def test_unrelated_drop(self):
        self.slot[2]["node"]=3
        with self.assertRaises(ValueError):self.run_case(self.slot)

    def test_early_continuation(self):
        self.slot[2]["ns"]=38
        with self.assertRaises(ValueError):self.run_case(self.slot)

    def test_wrong_result(self):
        self.direct[-1]["result"]=2
        with self.assertRaises(ValueError):self.run_case(self.direct)

    def test_double_owner(self):
        with self.assertRaises(ValueError):self.run_case(self.slot+self.direct[:1])

class BatchTest(unittest.TestCase):
    def test_same_rank_moves_to_tail(self):
        p=channel.Port()
        p.levels[32]={11:[dict(kind=1,moves=0,equal_moves=0)],22:[{}]}
        p.move(11,32,32,1,8)
        self.assertEqual(list(p.levels[32]),[22,11])

    def test_higher_priority_first(self):
        p=channel.Port()
        p.state="poll"
        p.levels[32][11]=[{}]
        p.levels[31][22]=[{}]
        with self.assertRaises(ValueError):p.choose(11,32,1,10,9)

    def test_previous_batch_clipped(self):
        def batch(i,ns,r):
            return dict(poll=ns-1,schedule=ns-2,batch=i,ch=1,pick=ns,rank=r,t=641,kind=1,
                offer=ns+2,first_run=ns+6,listen=ns+4,ack=ns+8,all=ns+9,size=1)
        batches=[batch(1,10,34),batch(2,20,33),batch(3,30,45)]
        v=dict(ranks=[(1,641,45)],batch=3,rank=45,add=14,pick=30,id=4,full=15,node=7,
               added=641,chosen=641,called=641,initial=45,moves=0,origin=3,run=36)
        t=defaultdict(list)
        blocking(t,"x",v,dict(task=1,seq=2),batches,{(1,2):[2],(1,3):[4]},[])
        z,=t["blocking"]
        self.assertEqual((z["higher"],z["equal"],z["prior_ns"],z["packing_ns"],z["offered_ns"]),(1,0,5,2,6))
        self.assertEqual(z["wait_ns"],sum(z[k] for k in
            ("packing_ns","offered_ns","work_or_listen_ns","feedback_ns","other_ns")))

if __name__=="__main__":unittest.main()
