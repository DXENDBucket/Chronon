import csv
from itertools import product
import unittest

import release_report as report
from release_report import run


def meets(r,c,d,p,amount,part,deadline):
    # Independent forward simulation in millionths of a nanosecond.
    scale=1_000_000
    end=0
    for t,a,b,z in zip(r,c,d,p,strict=True):
        end=max(end,t*scale)+(a+b+z)*scale-amount*(a if part=="pre" else b)
    return end<=deadline*scale


def table(name):
    with (run.EXP/(name+".csv")).open() as src:
        return list(csv.DictReader(src))


class ReleaseTests(unittest.TestCase):
    def assert_thresholds(self,rows,r,c,d,p,batch,period):
        for row in rows:
            n=(int(row["tick"])+1)*batch
            deadline=n//batch*period
            for k in ("pre","io"):
                limit=int(row[k+"_ppm"])
                args=(r[:n],c[:n],d[:n],p[:n])
                if limit<=1_000_000:
                    self.assertTrue(meets(*args,limit,k,deadline))
                if limit:
                    self.assertFalse(meets(*args,limit-1,k,deadline))

    def test_small_queues(self):
        for r in ([0,0,0,0],[1,2,5,8],[2,4,4,4],[0,1,3,4]):
            for c in product((0,2),repeat=4):
                for d in product((0,3),repeat=4):
                    p=[0,1,0,0]
                    work=[x+y+z for x,y,z in zip(c,d,p)]
                    expected=[max(r[j]+sum(work[j:i+1]) for j in range(i+1)) for i in range(4)]
                    self.assertEqual([t[0] for t in report.earliest(r,work)],expected)
                    bounds=list(report.cuts(r,c,d,p,batch=2,period=5))
                    self.assert_thresholds(bounds,r,c,d,p,2,5)

    def test_every_threshold_against_raw(self):
        groups={}
        for t in table("budget"):
            key=t["source"],int(t["fork"]),int(t["window"])
            groups.setdefault(key,[]).append(t)
        self.assertEqual(len(groups),72)
        actual={}
        for (source,f,w),rows in groups.items():
            self.assertEqual(len(rows),12)
            if source=="replay":
                if f not in actual:
                    actual[f]=report.duet.read(run.EXP/"runs"/str(f),"region")
                jobs=[j for j in actual[f] if j["window"]==w]
                start=next(i["anchor"] for i in report.duet.read(run.EXP/"runs"/str(f),"windows") if i["window"]==w)
                r=[j["release"]-start for j in jobs]
                c=[j["packed"]-j["begin"] for j in jobs]
                d=[j["end"]-j["packed"] for j in jobs]
                p=[0]*480
            else:
                folder=run.HOST/str(f)
                ticks=report.duet.read(folder,f"ticks{w}")
                with (folder/f"writes{w}.csv").open() as src:
                    jobs=list(csv.DictReader(src))
                r=[int(j["request"])-ticks[i//40]["begin"]+(i//40)*50_000_000 for i,j in enumerate(jobs)]
                c=[int(j["file_start"])-int(j["enter"]) for j in jobs]
                d=[int(j["file_stop"])-int(j["file_start"]) for j in jobs]
                p=[int(j["leave"])-int(j["file_stop"]) for j in jobs]
            self.assert_thresholds(rows,r,c,d,p,40,50_000_000)

    def test_orders_and_release_guard(self):
        plans=[run.order(f) for f in range(8)]
        report.check_order(plans)
        with self.assertRaisesRegex(ValueError,"balance"):
            report.check_order([plans[1],*plans[1:]])
        clock=[(20,list(range(1,41)))]
        data=[dict(index=i,release=i+1,begin=i+1,packed=i+1,data=i+1,end=i+2) for i in range(40)]
        self.assertEqual(report.timeline(data,0,clock,True)[0][-1][0],41)
        for changed in [dict(release=0),dict(begin=1),dict(packed=0),dict(index=0)]:
            with self.assertRaises(ValueError):
                report.timeline([data[0],{**data[1],**changed},*data[2:]],0,clock,True)

    def test_backlog_and_exposure(self):
        t=dict(first_start=0,first_end=10_000_000)
        old=[dict(packed=i,end=i+1) for i in range(40)]
        new=[dict(packed=10_000_000,end=11_000_000)]
        self.assertEqual(report.exposure(t,old+new,1),dict(old_io=40,same_io=0,old_slow=1))
        self.assertEqual(report.exposure(dict(t,first_end=10_000_001),old+new,1)["old_slow"],0)
        self.assertEqual(report.backlog([r["end"] for r in old+new],1,12),28)
        self.assertEqual(report.backlog([r["end"] for r in old+new],1,40),0)

    def test_archive_pairs(self):
        rows=table("trials")
        self.assertEqual(sum(int(t["old_slow"]) for t in rows),0)
        self.assertEqual(sum(int(t["old_slow"]) for t in table("host") if t["threads"]=="0"),23)
        for t in rows:
            self.assertLessEqual(int(t["burst_floor"]),int(t["floor"]))
            self.assertLessEqual(int(t["floor"]),int(t["region_response"]))
            self.assertEqual(int(t["work"]),int(t["pack"])+int(t["io"]))
        self.assertEqual(sum(int(r["late"]) for r in rows if r["arm"]=="6"),32)
        with self.assertRaisesRegex(ValueError,"missing pair"):
            list(report.pair([dict(fork=0,group=0,tick=1,arm=0)]))


if __name__=="__main__":
    unittest.main()
