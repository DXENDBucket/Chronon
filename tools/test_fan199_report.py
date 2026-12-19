import unittest
from unittest.mock import patch

import fan199_report as f


class Pressure(unittest.TestCase):
    def test_second_survives_later_views(self):
        for scene in (1,4,7):
            pulse=scene*16
            with patch.multiple(f.d,FANS=(3,)*8):
                f.expected.cache_clear()
                self.assertEqual(f.expected(pulse,scene),f.ref.expected(pulse,3))
            f.expected.cache_clear()
            answer,middle=f.expected(pulse,scene)
            self.assertNotEqual(answer,f.ref.digest(pulse,f.d.FANS[scene]))
            self.assertEqual(middle,f.ref.expected(pulse,3)[1])

    def test_missing_operation(self):
        rows=f.ref.read(f.d.EXP/"runs/1N.csv.gz")
        with patch.multiple(f.ref,FANS=f.d.FANS,MOVES=f.d.MOVES,expected=f.expected):
            f.audit(rows,"1N")
            rows[768]["subscribers"]-=1
            with self.assertRaisesRegex(ValueError,"phase"):
                f.audit(rows,"1N")


if __name__=="__main__":
    unittest.main()
