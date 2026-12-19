from pathlib import Path
import tempfile
import unittest

import cross225_report as r


class Cross(unittest.TestCase):
    def test_plan(self):
        for name,n,local,shared,cells in [
            ("A",390,326,327,{(6,6)}),("B",405,327,331,{(7,0),(8,0),(7,1),(6,6)})]:
            j,s=r.MODELS[name]
            self.assertEqual(r.prev.counts(j),(644,534,n,0,shared))
            self.assertEqual(r.prev.counts(s),(644,534,n,0,local))
            self.assertEqual({(i%64-16,i//64-16) for i in range(2048) if j[i]!=s[i]},cells)
            self.assertTrue(all((a,b)==(23,7) for a,b in zip(j,s) if a!=b))

    def test_previous_position(self):
        a=r.MODELS["A"][0]
        cover=[dict(zip(r.prev.FIELDS,r.prev.counts(a)))]*768
        rows=list(r.compare("0VT",a*768,cover))
        self.assertEqual(rows[127]["shared"],0)
        self.assertEqual(rows[127]["separate"],1)
        self.assertGreater(rows[128]["shared"],0)
        self.assertEqual(rows[128]["other"],0)
        self.assertEqual(rows[128]["other_separate"],1)

    def test_position_record(self):
        pos="[208.5d, -60.0d, 99.5d]\n"*3
        r.positions(pos,[r.d.A])
        with self.assertRaisesRegex(ValueError,"actual player"):
            r.positions(pos,[r.d.B])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(r.d.EXP,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(r.d.EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
