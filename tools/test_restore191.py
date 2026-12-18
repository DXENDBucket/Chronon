import json
from pathlib import Path
import tempfile
import shutil
import unittest
from unittest.mock import patch
import restore191 as app
import restore191_report as report


class ColdBoot(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.home=self.root/"server"
        self.store=self.root/"backups"
        self.target=self.root/"restored"
        self.home.mkdir()
        shutil.copyfile(app.LIVE,self.home/"live.py")
        (self.home/"mods").mkdir()
        (self.home/"mods/test.jar").write_bytes(b"mock")
        (self.home/"install.json").write_text(json.dumps(dict(format=5,version="1.21.1",
            files=app.rt.inventory(self.home))))
        (self.home/"prepared").touch()
        (self.home/"eula.txt").write_text("eula=true")
        self.world=self.home/"world"
        (self.world/"region").mkdir(parents=True)
        (self.world/"region/r.0.0.mca").write_bytes(b"r"*8192)
        (self.world/"level.dat").write_bytes(b"same")
        app.rt.seal(self.home)

    def test_old_pending(self):
        pending=app.backup(self.home,self.store)
        (self.world/"level.dat").write_bytes(b"later")
        app.rt.seal(self.home)
        issued=app.backup(self.home,self.store)
        self.assertNotEqual(pending,issued)
        (self.home/"session.open").touch()
        with self.assertRaisesRegex(ValueError,"unclean"): app.backup(self.home,self.store)
        app.restore(self.home,self.store,self.target,pending)
        self.assertEqual((app.rt.checked(self.target,True)/"level.dat").read_bytes(),b"same")
        with self.assertRaisesRegex(ValueError,"new destination"):
            app.restore(self.home,self.store,self.target,issued)

    def test_incompatible(self):
        key=app.backup(self.home,self.store)
        (self.home/"mods/test.jar").write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError,"changed install"):
            app.restore(self.home,self.store,self.target,key)
        self.assertFalse(self.target.exists())

    def test_no_live_world_fallback(self):
        key=app.backup(self.home,self.store)
        pack=next(self.store.glob("*/*/pack"))
        pack.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError,"changed block"):
            app.restore(self.home,self.store,self.target,key)
        self.assertFalse(self.target.exists())

    def test_interrupted_install_cannot_start(self):
        key=app.backup(self.home,self.store)
        with patch.object(app.rt,"seal",side_effect=PermissionError("denied")):
            with self.assertRaises(PermissionError):
                app.restore(self.home,self.store,self.target,key)
        self.assertTrue((self.target/"session.open").exists())
        self.assertFalse((self.target/"sealed.json").exists())
        with self.assertRaisesRegex(ValueError,"new destination"):
            app.restore(self.home,self.store,self.target,key)

    def test_no_written_proof(self):
        with self.assertRaisesRegex(ValueError,"restore proof"):
            list(report.analyze(dict(sources=report.d.sources(),refused_missing=False)))


if __name__=="__main__":
    unittest.main()
