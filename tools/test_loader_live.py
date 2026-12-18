"""Exercise the public launcher without a local game installation."""
import json
from pathlib import Path
import tempfile
import unittest

import loader_live as build
from live_testbed import runtime


class LiveLauncher(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name).resolve()
        self.live=runtime(build.SRC)

    def test_no_seed_on_restart_or_conflict(self):
        world=self.home/"world"
        world.mkdir()
        with self.assertRaisesRegex(ValueError,"pre-existing"):
            self.live.prepare(self.home,None)
        (self.home/"prepared").touch()
        with self.assertRaisesRegex(ValueError,"missing workshop"):
            self.live.prepare(self.home,None)
        (world/"level.dat").write_bytes(b"existing")
        (world/"region").mkdir()
        (world/"region/r.0.0.mca").touch()
        self.live.prepare(self.home,None)
        self.assertEqual((world/"level.dat").read_bytes(),b"existing")

    def test_loopback(self):
        default=self.home/"default.properties"
        default.write_text(build.PROPS,encoding="ascii")
        self.live.properties(self.home,25576)
        lines=(self.home/"server.properties").read_text().splitlines()
        self.assertEqual([s for s in lines if s.startswith("server-ip=")],["server-ip=127.0.0.1"])
        self.assertEqual([s for s in lines if s.startswith("server-port=")],["server-port=25576"])
        self.assertIn("enable-rcon=false",lines)
        with self.assertRaises(ValueError):
            self.live.properties(self.home,65536)
        default.write_text(build.PROPS.replace("127.0.0.1","0.0.0.0"),encoding="ascii")
        with self.assertRaisesRegex(ValueError,"loopback"): self.live.properties(self.home,25576)

    def test_install_integrity(self):
        mods=self.home/"mods"
        mods.mkdir()
        jar=mods/"fixture.jar"
        jar.write_bytes(b"native")
        lock=dict(format=2,version="1.21.1",files={"mods/fixture.jar":self.live.digest(jar)})
        (self.home/"install.json").write_text(json.dumps(lock))
        (self.home/"eula.txt").write_text("eula=true\n")
        self.assertEqual(self.live.verify(self.home),lock)
        (mods/"other.JAR").touch()
        with self.assertRaisesRegex(ValueError,"unexpected mod"): self.live.verify(self.home)
        jar.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"changed install"): self.live.verify(self.home)

    def test_single_controller(self):
        with self.live.exclusive(self.home):
            with self.assertRaises(OSError),self.live.exclusive(self.home): pass
        with self.live.exclusive(self.home): pass


if __name__=="__main__":
    unittest.main()
