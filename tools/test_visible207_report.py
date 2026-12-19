import unittest
from unittest.mock import patch
import visible207_report as v

PATH=v.d.EXP/"runs"


class Visibility(unittest.TestCase):
    def test_positions(self):
        for j in ("0N","0F","0M","0A","0C"):
            rows,stock=v.one(PATH,j)
            self.assertEqual(stock["collected"],20480)
            self.assertEqual(len(rows),768)

    def test_damaged(self):
        rows=v.read(PATH/"0N.csv.gz")
        for key in ("players","hash","session_n","seq","root_n","scope","sent","probes","payload"):
            with self.subTest(key=key),patch.object(v,"read",return_value=rows):
                rows[144][key]^=1
                with self.assertRaises(ValueError):
                    v.one(PATH,"0N")
                rows[144][key]^=1
        with patch.object(v,"read",return_value=rows):
            for row in rows:
                row["pkt_out"]=0
            with self.assertRaisesRegex(ValueError,"packets"):
                v.one(PATH,"0N")

    def test_observations(self):
        for j,a,b,pattern in (("0A","LEVER_23_true","LEVER_23_false","lever sequence"),
                              ("0F","512.500000","12.500000","position"),
                              ("0M","ChrononTwo joined the game","","is not in list|session")):
            with self.subTest(case=j):
                log=v.d.Path.read_text
                def modified(p,*args,**kw):
                    text=log(p,*args,**kw)
                    return text.replace(a,b) if p.name==j+".txt" else text
                with patch.object(v.d.Path,"read_text",modified),self.assertRaisesRegex(ValueError,pattern):
                    v.one(PATH,j)


if __name__=="__main__":
    unittest.main()
