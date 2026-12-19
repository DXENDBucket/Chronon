import unittest

import ticks215_report as report


class Ticks215Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=report.load(report.EXP/"runs")

    def test_archive(self):
        tables=report.summarize(self.data)
        self.assertEqual(len(tables["pairs.csv"]),9)
        self.assertEqual(len(tables["capacity.csv"]),144)
        self.assertEqual(sum(x["n"] for x in tables["timing.csv"]),6912)

    def test_order(self):
        rows=self.data["0W"].copy()
        rows[0]=dict(rows[0],order=rows[report.WARM+report.SAMPLE]["order"])
        with self.assertRaisesRegex(ValueError,"callbacks"):
            report.verify("0W",rows)

    def test_heap_required(self):
        rows=self.data["0W"].copy()
        i=report.WARM+report.SAMPLE
        rows[i]=dict(rows[i],fallback=0)
        with self.assertRaisesRegex(ValueError,"dispatch"):
            report.verify("0W",rows)

    def test_pulse(self):
        rows=self.data["0V"].copy()
        rows[-1]=dict(rows[-1],powered=0)
        with self.assertRaisesRegex(ValueError,"callbacks"):
            report.verify("0V",rows)

    def test_future_work(self):
        rows=self.data["2V"].copy()
        rows[-1]=dict(rows[-1],blockQueue=0)
        with self.assertRaisesRegex(ValueError,"callbacks"):
            report.verify("2V",rows)

    def test_missing_tick(self):
        with self.assertRaisesRegex(ValueError,"row count"):
            report.verify("1W",self.data["1W"][1:])

    def test_overlap(self):
        rows=self.data["1W"].copy()
        rows[1]=dict(rows[1],begin=rows[0]["begin"]+rows[0]["work"]-1)
        with self.assertRaisesRegex(ValueError,"time reversal"):
            report.verify("1W",rows)


if __name__=="__main__":
    unittest.main()
