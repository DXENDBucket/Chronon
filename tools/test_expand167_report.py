import unittest
from test_blast158_report import table
import expand167_runs as d


class Expansion(unittest.TestCase):
    def test_width(self):
        groups=table(d.EXP,"groups")
        self.assertEqual(len(groups),6)
        for g in groups:
            n=int(g["n"])
            self.assertIn(n,(155648,233472,311296))
            self.assertEqual(int(g["made"]),n*110*(3 if n==311296 else 1))
        self.assertEqual(len(table(d.EXP,"matched")),6)
        for cell in table(d.EXP,"work"):
            self.assertEqual(int(cell["made"]),int(cell["n"])*128)

    def test_coverage(self):
        for n in d.COUNTS:
            trial=d.Trial(n)
            j=next(iter(trial.JOBS))
            rows=d.batch.h.host.records(d.EXP/str(n)/f"runs/{j}-ticks.csv.gz")
            rows[512]["ticking"]=n-1
            with self.assertRaises(ValueError):
                list(trial.annotate(rows,trial.JOBS[j]))


if __name__=="__main__":
    unittest.main()
