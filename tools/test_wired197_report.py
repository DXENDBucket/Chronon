import unittest
import tempfile
from pathlib import Path
import json

import wired197_report as w


class Wired(unittest.TestCase):
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            w.report(w.d.EXP,Path(tmp))
            self.assertEqual(len((Path(tmp)/"commits.csv").read_text().splitlines()),7)

    def test_reject_changed_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            import shutil
            shutil.copytree(w.d.EXP/"runs",folder/"runs")
            p=folder/"runs/manifest.json"
            m=json.loads(p.read_text())
            m["server"]["chronon.jar"]=json.loads((w.d.prior.EXP/"runs/manifest.json").read_text())["server"]["chronon.jar"]
            p.write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,"runtime delta"):
                w.report(folder,folder/"out")


if __name__=="__main__":
    unittest.main()
