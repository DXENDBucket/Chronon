import unittest
import planes129_report as r


class Observation(unittest.TestCase):
    def test_output_quotient(self):
        self.assertEqual(r.emit((0,7)),r.emit((8,0)))
        self.assertNotEqual(r.emit((6,0)),r.emit((7,0)))
        self.assertNotEqual(r.reach((7,0)),r.reach((8,0)))

    def test_joint_bits(self):
        self.assertEqual(r.bounds(2)["readable_bits"],7)
        self.assertEqual(r.bounds(2)["distinct_outputs"],36)
        self.assertEqual(r.bounds(8)["readable_bits"],26)
        self.assertEqual(r.bounds(61440)["planes_bits"],245760)


if __name__=="__main__":
    unittest.main()
