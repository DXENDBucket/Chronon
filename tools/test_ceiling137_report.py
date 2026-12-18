import unittest
from ceiling137_report import debt,pressure,BUDGET


class Pressure(unittest.TestCase):
    def test_off_phase_burst(self):
        rows=[]
        begin=0
        for i in range(41):
            wall=BUDGET*2 if 15<=i<25 else BUDGET//2
            rows.append(dict(begin_ns=begin,wall_ns=wall))
            begin+=wall+(10_000_000 if i==20 else 0)
        self.assertEqual(debt(rows[:-1]),(0,125_000_000))
        self.assertEqual(pressure(rows[:-1],rows[-1]),
                         dict(max_work_20_ms=1250,max_span_20_ms=1260,peak_lag_ms=500))

    def test_three_windows(self):
        heavy=[{"wall_ns":2*BUDGET}]*20
        light=[{"wall_ns":BUDGET//2}]*20
        self.assertEqual(debt(heavy*3+light*6),(3,0))
        self.assertEqual(debt(light*6+heavy*3),(3,BUDGET*60))
        self.assertEqual(debt(heavy+light+heavy)[0],1)
        with self.assertRaises(ValueError):
            debt(light[:-1])


if __name__=="__main__":
    unittest.main()
