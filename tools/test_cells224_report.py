from pathlib import Path
import tempfile
import unittest

import cells224_report as r


class Cells(unittest.TestCase):
    def test_predictions_frozen(self):
        prediction={"0VN":(361,289,203,0,163),"1VN":(289,225,195,0,195),
                    "0VF":(722,578,404,0,326),"2VN":(361,289,203,203,163)}
        for j,(view,sim,mobs) in r.d.PLAN.items():
            xs=[12.5,522.5] if j.endswith("F") else [12.5]
            self.assertEqual(r.counts(r.masks(view,sim,xs,mobs)),prediction[j])

    def test_wrong_location_equal_totals(self):
        model=r.masks(8,5,[12.5],False)
        cover=[dict(zip(r.FIELDS,r.counts(model)))]*768
        data=bytearray(model*768)
        a,b=data.index(23),data.index(7)
        data[a],data[b]=data[b],data[a]
        first=next(r.compare("0VN",data,cover))
        self.assertEqual(first["differences"],2)
        data[a]=16
        with self.assertRaisesRegex(ValueError,"mask order"):
            next(r.compare("0VN",data,cover))
        data[a]=0
        with self.assertRaisesRegex(ValueError,"per-cell counts"):
            next(r.compare("0VN",data,cover))

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(r.d.EXP,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(r.d.EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
