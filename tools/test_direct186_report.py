import unittest
import direct186_report as r


class Binding(unittest.TestCase):
    def test_generate_pinned_names(self):
        self.assertEqual(r.run.generate("c.@method@(x)",{"method":"a_"}),"c.a_(x)")
        with self.assertRaises(KeyError): r.run.generate("@other@",{})
        with self.assertRaises(ValueError): r.run.generate("@bad@",{"bad":"a(x)"})

    def test_same_history(self):
        before=r.read(r.run.base.EXP/"runs/0S.csv.gz")
        after=r.read(r.run.EXP/"runs/0S.csv.gz")
        r.compare(before,after)
        after[199]["hash"]+=1
        with self.assertRaisesRegex(ValueError,"199 hash"): r.compare(before,after)

    def test_gaps(self):
        data=r.gaps("j","s",[dict(begin=10,wall=6),dict(begin=20,wall=42)])
        self.assertEqual(data["max_gap_us"],.004)
        self.assertEqual(data["span_ms"],.000052)


if __name__=="__main__":
    unittest.main()
