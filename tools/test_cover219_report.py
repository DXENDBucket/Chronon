import unittest
from pathlib import Path
import tempfile
import cover219_report as r

PATH=r.d.EXP/"runs"


class Coverage(unittest.TestCase):
    def test_stock_and_inputs(self):
        for a in ("S","E","B","N","M","F","T","V","D","O","U"):
            with self.subTest(scene=a):
                rows,loop,stock,requests,data=r.one(PATH,"0"+a)
                self.assertEqual(stock["physical"],40960)
                self.assertEqual(len(requests),26 if a=="O" else 0)
                self.assertEqual(len(data),0 if a=="U" else 768)
                self.assertEqual({row["players"] for row in rows},{len(r.people(a))})

    def test_inner_clock_and_draws(self):
        _,loop,_,_,data=r.one(PATH,"0N")
        for k in ("step","ticking","near","inhabited","simulated","sections","draws",
                  "block","fluid","filter_ns","tracking_ns","simulation_ns"):
            with self.subTest(k=k):
                original=data[430][k]
                data[430][k]=10**12
                with self.assertRaises(ValueError):
                    r.validate_cover(data,loop)
                data[430][k]=original
        with self.assertRaises(ValueError):
            r.validate_cover(data[1:],loop)

    def test_movement_is_real(self):
        _,loop,_,_,data=r.one(PATH,"0T")
        self.assertGreater(len({s["footprint"] for s in data}),1)
        for k in ("promoted","submitted","ready","sent","dropped"):
            self.assertGreater(sum(s[k] for s in data),0,k)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(PATH.parent,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(PATH.parent/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
