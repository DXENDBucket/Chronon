import tempfile
from pathlib import Path
import unittest
import matrix136_report as r


class Mutations(unittest.TestCase):
    def test_adversary(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            data=(r.current.EXP/"runs/exercise.txt").read_text()
            r.inspect(r.current.EXP/"runs")
            for key in ("transfers","canceled","earlier","later","saves"):
                bad=r.re.sub(key+r"=\d+",key+"=0",data)
                (path/"exercise.txt").write_text(bad)
                with self.assertRaises(ValueError):
                    r.inspect(path)


if __name__=="__main__":
    unittest.main()
