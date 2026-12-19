import unittest

import bound192_report as b


class Production(unittest.TestCase):
    def test_same_curve(self):
        rows=b.ref.read(b.d.EXP/"runs/1B.csv.gz")
        b.audit(rows,"1B")
        for key in ("sets","holds","lookups","image_B","bound"):
            with self.subTest(key=key):
                rows[768][key]-=1
                with self.assertRaisesRegex(ValueError,"adapter"):
                    b.calls(rows,1)
                rows[768][key]+=1

    def test_postwrite(self):
        rows=b.ref.read(b.d.EXP/"runs/0A.csv.gz")
        b.audit(rows,"0A")
        rows[384]["reads"]-=1
        with self.assertRaisesRegex(ValueError,"slot reads"):
            b.audit(rows,"0A")


if __name__=="__main__":
    unittest.main()
