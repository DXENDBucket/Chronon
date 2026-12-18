import unittest
import overlay146_report as r


class Comparator(unittest.TestCase):
    def test_commit_points(self):
        lines=(r.d.EXP/"runs/Cwhole.txt").read_text().splitlines()
        r.trace("Cwhole",lines)
        for field in ("SH overlay=", "SH notice=", "SH write=0/2/", "SH inspect=", "SH done=3"):
            i=next(i for i,line in enumerate(lines) if line.startswith(field))
            with self.assertRaises(ValueError):
                r.trace("Cwhole",lines[:i]+lines[i+1:])

    def test_covered(self):
        self.assertEqual(r.read("SH overlay=0/0/1/4")[1],2)
        for line in ("SH overlay=0/0/1/1","SH overlay=1/0/1/1","SH overlay=0/0/1"):
            with self.assertRaises(ValueError):
                r.read(line)


if __name__=="__main__":
    unittest.main()
