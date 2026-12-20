import unittest
from struct import pack,unpack
import repeat270_report as costs
import inline271_report as inline
import service272_report as service


class InterferenceTests(unittest.TestCase):
    def test_no_nested_credit(self):
        rows=[dict(step=i,span=100,idle=19,yield_ns=1,body=61,engine=7,
                   park_ns=16,unload_ns=25,player_ns=20) for i in range(1,769)]
        cover=[dict(step=i) for i in range(1,769)]
        sample=costs.split(rows,cover)[0]
        self.assertEqual([sample[k] for k in costs.FIELDS],[80,20,25,12,7,16])
        rows[-1]["player_ns"]=37
        with self.assertRaises(ValueError):costs.split(rows,cover)
        with self.assertRaises(ValueError):costs.split(rows,cover[:-1])

    def test_confirmed_an_earlier_position_is_not_confirmed_now(self):
        def v(e,ns,a,b=0):return dict(event=e,ns=ns,x=32,a=a,b=b)
        t=dict(packet=[dict(job="j",x=32,packet=10,sim=7,teleport=9,ack=12,cut=20,status="awaiting",saved=0)],
               action=[dict(job="j",x=32,before=0,apply=5,sim=7,server=-1)],confirm=[])
        costs.confirmations(t,"j",[v("order",100,1),v("ack",102,1045,8),v("ack",112,1045,9)])
        q,=t["confirm"]
        self.assertEqual((q["previous"],q["before"],q["matched"],q["saved"]),(8,1,12,0))
        t["packet"][0]["saved"]=1
        with self.assertRaises(ValueError):costs.confirmations(t,"j",[v("order",100,1)])

    def test_same_target_different_ids(self):
        def bits(x):return unpack(">q",pack(">d",x))[0]
        def event(name,a,ns):return dict(event=name,step=129,x=32,a=a,b=bits(522.5),c=bits(10.5),ns=ns)
        a=event("position",4,150)
        b=event("fast",bits(522.5),160)
        c=event("position",5,161)
        result=inline.origins([a,b,c])
        self.assertEqual([r["fast"] for r in result.values()],[0,1])
        self.assertEqual(result[32,5]["incoming"],522.5)
        for bad in ([a,b],[a,a],[a,b,c|dict(step=130)],[a,b,c|dict(b=bits(10.5))]):
            with self.assertRaises(ValueError):inline.origins(bad)

    def test_late_packet_is_rejected_only_after_leaving(self):
        chain=[dict(event="packet",a=21,ns=101),dict(event="enabled",a=1),
               dict(event="reach",a=0),dict(event="handled",a=0,ns=102)]
        pos=dict(x=0,target=10.5,ns=100)
        self.assertEqual(service.verify_gate(224,1,99,3594.5,chain,pos,None),"reach")
        for bad in (pos|dict(x=224),pos|dict(ns=98),pos|dict(target=3594.5)):
            with self.assertRaises(ValueError):service.verify_gate(224,1,99,3594.5,chain,bad,None)

    def test_vertical_correction_keeps_the_actual_teleport_id(self):
        val=lambda y:unpack(">q",pack(">d",y))[0]
        order=dict(event="order",x=32,step=129,ns=10)
        first=order|dict(event="position",a=5,ns=20)
        vertical=first|dict(event="vertical",ns=23,a=val(-60.125),b=val(-60),c=0)
        second=first|dict(a=6,ns=24)
        self.assertEqual(service.resolve([order,first,vertical,second]),
                         {(32,6):dict(y=-60.0,requested=-60.125,wrong=0,issued=14)})
        for bad in ([vertical],[vertical,vertical],[vertical,second|dict(x=64)]):
            with self.assertRaises(ValueError):service.resolve([order,*bad])

    def test_replay_original_priority_and_same_level(self):
        p=inline.queue.Port()
        for i,k in enumerate([42,48,52]):
            p.levels[5 if i else 6][k]=[dict(kind=1,id=i,moves=0,equal_moves=0,add=1)]
        p.pending=3
        p.state="poll"
        p.polled=p.wake=1
        with self.assertRaises(ValueError):p.choose(42,6,1,2,1)
        with self.assertRaises(ValueError):p.choose(52,5,1,2,1)
        p.move(42,6,5,1,1)
        self.assertEqual(p.choose(48,5,1,2,1)[0]["id"],1)


if __name__=="__main__":unittest.main()
