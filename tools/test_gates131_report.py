import tempfile
import unittest
from pathlib import Path

import gates131_report as r


class Control(unittest.TestCase):
    def mutate(self,old,new):
        src=r.d.EXP/"runs"
        with tempfile.TemporaryDirectory() as folder:
            dst=Path(folder)
            for ext in ("txt","dat","bin"):
                f=src/("Ccut."+ext)
                data=f.read_bytes()
                if ext=="txt":
                    self.assertIn(old,data)
                    data=data.replace(old,new,1)
                (dst/f.name).write_bytes(data)
            r.verify(dst,"Ccut")

    def test_prior_time(self):
        with self.assertRaisesRegex(ValueError,"observations"):
            self.mutate(b"EV B0 8/1/0 6/1/0",b"EV B0 8/1/0 7/1/0")

    def test_rollback(self):
        with self.assertRaisesRegex(ValueError,"observations"):
            self.mutate(b"EV X0 8/1/0 0/0/0",b"EV X0 8/1/0 6/1/0")

    def test_missing_controller(self):
        with self.assertRaisesRegex(ValueError,"two modules"):
            self.mutate(b"control.Traffic",b"line.Press")

    def test_bad_cut(self):
        with self.assertRaisesRegex(ValueError,"slot or mass"):
            r.disk((r.d.EXP/"runs/Ccut.bin").read_bytes(),16)

    def test_saved_cancel(self):
        self.assertEqual(r.command((r.d.EXP/"runs/Ccut.dat").read_bytes()),(0x80008,1))


if __name__=="__main__":
    unittest.main()
