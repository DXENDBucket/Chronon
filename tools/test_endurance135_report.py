import unittest
import endurance135_report as r


class Saved(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=r.d.EXP/"final"/"0A135C-0.bin"
        cls.data=path.read_bytes()

    def test_chunk(self):
        row=r.disk(self.data,0)
        self.assertEqual(row["product"],5898240)
        self.assertEqual(row["slots"],92160)

    def test_substitute_chunk(self):
        with self.assertRaisesRegex(ValueError,"coordinates"):
            r.disk(self.data,32)

    def test_truncated(self):
        with self.assertRaises(ValueError):
            r.disk(self.data[:-1],0)


if __name__=="__main__":
    unittest.main()
