import tempfile
from pathlib import Path
import unittest
import bridge138_report as r


class Portability(unittest.TestCase):
    def test_mid_turn(self):
        events=["EV B0 8/1/0 6/1/0","EV X0 8/1/0 0/0/0"]
        r.compare(events,events)
        for wrong in (events[::-1],events[:1],[events[0].replace("6/","7/"),events[1]]):
            with self.assertRaises(ValueError):
                r.compare(events,wrong)

    def test_artifact_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            host,adapter,press,gate=[path/name for name in ("host","adapter","press","gate")]
            for p in (host,adapter,press,gate):
                p.write_bytes(p.name.encode())
            sha=r.d.lab.digest
            meta=dict(host=sha(host),bridge=sha(adapter),modules={p.name:sha(p) for p in (press,gate)})
            built=([],host,[press,gate])
            r.d.keep(path/"ok",built,adapter,meta)
            self.assertEqual((path/"ok"/"press").read_bytes(),b"press")
            with self.assertRaises(FileExistsError):
                r.d.keep(path/"ok",built,adapter,meta)
            press.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError,"artifact"):
                r.d.keep(path/"wrong",built,adapter,meta)

    def test_work(self):
        with self.assertRaises(ValueError):
            r.compare(["LINE tick=1 time=13 work=8"],["LINE tick=1 time=14 work=0"])


if __name__=="__main__":
    unittest.main()
