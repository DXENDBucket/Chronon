from collections import defaultdict
import unittest
import full243_report as p


class Full(unittest.TestCase):
    def test_union_and_tail(self):
        jobs=[dict(start_ns=0,sort_ns=a,span_ns=b,work=k,posted=768,wrapped=t,finished=1153)
              for k,(a,b,t) in enumerate(((1,5,768),(4,8,768),(2,4,768),(9,11,1153)))]
        self.assertEqual(p.intervals(jobs),[[1,8],[9,11]])
        out=defaultdict(list)
        p.service(out,"j",jobs)
        tail=out["service"][-2]
        self.assertEqual((tail["step"],tail["before"],tail["after"],tail["oldest_before"]),(1152,1,3,384))
        self.assertEqual(out["service"][-1]["finished"],4)

    def test_stages(self):
        rows=[f"3,{n},full,3,0,6,7,9,{k},1" for k,n in enumerate([10,20,30,40,60,90])]
        work=defaultdict(list)
        self.assertEqual(list(p.consume({},"test",rows,work)),[])
        v=work[3][0]
        self.assertEqual([v[k+"_ns"] for k in ("sort","executor","bridge","conversion","completion","span")],
                         [10,10,10,20,30,80])
        with self.assertRaisesRegex(Exception,"unfinished"):
            list(p.consume({},"test",rows[:-1],defaultdict(list)))
        with self.assertRaisesRegex(Exception,"order"):
            list(p.consume({},"test",[rows[0],rows[2]],defaultdict(list)))

    def test_cannot_join_by_position(self):
        t=defaultdict(list)
        rows=[f"3,{n},full,3,0,6,7,9,{k},1" for k,n in enumerate([10,20,30,40,60,90])]
        work=defaultdict(list)
        list(p.consume(t,"test",rows,work))
        t["dependencies"]=[dict(job="test",span_ns=10**10,start_ns=12,until_continuation_ns=76,
                                 source=id,x=6,z=7,level=11) for id in (3,18)]
        p.match(t,"test",work)
        self.assertEqual([v["unique"] for v in t["crossing"]],[1,0])
        self.assertEqual(t["crossing"][0]["sorting_overlap_ns"],8)


if __name__=="__main__":
    unittest.main()
