"""Offline archive and protocol checks. client_smoke.py covers installation and the game."""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile
import client_installer as b


class ClientDistribution(unittest.TestCase):
    def test_contents(self):
        with ZipFile(b.RELEASE) as jar:
            self.assertIsNone(jar.testzip())
            self.assertIn(b"Main-Class: dev.chronon.client.Installer\r\n",jar.read("META-INF/MANIFEST.MF"))
            self.assertEqual(set(jar.namelist()),{"META-INF/MANIFEST.MF","chronon-client.jar"}|
                             {b.PREFIX+name+".class" for name in ("Install","Installer","Installer$1","Hourglass","Glass")})
            with ZipFile(BytesIO(jar.read("chronon-client.jar"))) as boot:
                self.assertIsNone(boot.testzip())
                self.assertEqual(set(boot.namelist()),{b.PREFIX+k+".class" for k in ("Bootstrap","Glass",*b.ADAPTERS,*b.MODEL)})
                for name in boot.namelist():
                    code=boot.read(name)
                    self.assertEqual(code[:4],b"\xca\xfe\xba\xbe")
                    self.assertEqual(int.from_bytes(code[6:8],"big"),65)  # Java 21
                    self.assertNotIn(b"accessToken",code)
                    for adapter in b.ADAPTERS:
                        self.assertNotIn(("L"+adapter+";").encode("ascii"),code)
                self.assertIn(b"net.minecraft.client.main.Main",boot.read(b.PREFIX+"Bootstrap.class"))
                self.assertEqual(boot.read(b.PREFIX+"Glass.class"),jar.read(b.PREFIX+"Glass.class"))
                self.assertIn(b"LOADER  /  10",jar.read(b.PREFIX+"Glass.class"))
                self.assertIn(b"\x01\x00\x0210",jar.read(b.PREFIX+"Hourglass.class"))
                self.assertNotIn(b"JWindow",boot.read(b.PREFIX+"Bootstrap.class"))
                for name in b.ADAPTERS:
                    code=boot.read(b.PREFIX+name+".class")
                    self.assertIn((b.PREFIX+name).encode("ascii"),code)
                    self.assertNotIn(b"\x01"+len(name).to_bytes(2,"big")+name.encode("ascii"),code)

    def test_reproducible_packaging(self):
        with ZipFile(b.RELEASE) as jar:
            data={k:jar.read(k) for k in reversed(jar.namelist())}
        self.assertEqual(b.jar(data),b.RELEASE.read_bytes())
        self.assertIn(b.RELEASE.name,(b.RELEASE.parent/"Install Chronon Demo10.cmd").read_text(encoding="ascii"))

    def test_protocol(self):
        jdk=Path(os.environ.get("JDK21",os.environ.get("JAVA_HOME","C:/Program Files/Java/jdk-21")))
        with ZipFile(b.RELEASE) as jar,tempfile.TemporaryDirectory() as directory:
            entry=Path(directory)/"chronon-client.jar"
            entry.write_bytes(jar.read(entry.name))
            subprocess.run([jdk/"bin/java","-cp",entry,b.SRC.parent/"tests/WorkshopTest.java"],check=True)


if __name__=="__main__":
    unittest.main()
