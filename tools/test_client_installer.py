"""Archive-only checks. tools/client_smoke.py covers installation and the actual game on Windows."""
from io import BytesIO
import unittest
from zipfile import ZipFile
import client_installer as b


class ClientDistribution(unittest.TestCase):
    def test_contents(self):
        with ZipFile(b.RELEASE) as jar:
            self.assertIsNone(jar.testzip())
            self.assertIn(b"Main-Class: dev.chronon.client.Installer\r\n",jar.read("META-INF/MANIFEST.MF"))
            self.assertEqual(set(jar.namelist()),{"META-INF/MANIFEST.MF","chronon-client.jar"}|
                             {b.PREFIX+name+".class" for name in ("Install","Installer","Installer$1","Hourglass")})
            with ZipFile(BytesIO(jar.read("chronon-client.jar"))) as boot:
                self.assertIsNone(boot.testzip())
                self.assertEqual(set(boot.namelist()),{b.PREFIX+k+".class" for k in ("Bootstrap","Hourglass")})
                for name in boot.namelist():
                    code=boot.read(name)
                    self.assertEqual(code[:4],b"\xca\xfe\xba\xbe")
                    self.assertEqual(int.from_bytes(code[6:8],"big"),65)  # Java 21
                    self.assertNotIn(b"accessToken",code)
                self.assertIn(b"net.minecraft.client.main.Main",boot.read(b.PREFIX+"Bootstrap.class"))
                self.assertEqual(boot.read(b.PREFIX+"Hourglass.class"),jar.read(b.PREFIX+"Hourglass.class"))

    def test_reproducible_packaging(self):
        with ZipFile(b.RELEASE) as jar:
            data={k:jar.read(k) for k in reversed(jar.namelist())}
        self.assertEqual(b.jar(data),b.RELEASE.read_bytes())
        self.assertIn(b.RELEASE.name,(b.RELEASE.parent/"Install Chronon.cmd").read_text(encoding="ascii"))


if __name__=="__main__":
    unittest.main()
