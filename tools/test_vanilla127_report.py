import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import vanilla127_report as r


class Host(unittest.TestCase):
    def test_retry_and_power(self):
        a=r.oracle("whole")
        self.assertEqual(a,r.oracle("cut")+r.oracle("resume"))
        self.assertEqual([row[-1] for row in a[7:]],[252,1,0,2])
        self.assertEqual([row[-2] for row in a[7:]],[1,0,0,0])
        self.assertEqual([row[2] for row in a[7:]],[0x58,0x60,0x70,0])

    def test_tamper(self):
        text=(r.d.EXP/"runs/resume.txt").read_text()
        for key,value in (("canceled=1","canceled=0"),("made=252","made=253"),("LINE armed=","missing=")):
            with self.subTest(key),TemporaryDirectory() as tmp:
                self.assertIn(key,text)
                (Path(tmp)/"resume.txt").write_text(text.replace(key,value))
                with self.assertRaises(ValueError):
                    r.verify(Path(tmp),"resume")


if __name__=="__main__":
    unittest.main()
