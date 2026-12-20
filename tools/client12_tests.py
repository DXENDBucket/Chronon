"""Run release checks without a game cache. Pass the staged installer before release."""
import argparse
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile
import client12_installer as b


def check(ok,message):
    if not ok: raise ValueError(message)


def test(file):
    with ZipFile(file) as archive:
        check(archive.testzip() is None and b"Main-Class: dev.chronon.client.Installer\r\n" in
              archive.read("META-INF/MANIFEST.MF"),"entry")
        check(set(archive.namelist())=={"META-INF/MANIFEST.MF","chronon-client.jar"}|
              {b.PREFIX+name+".class" for name in ("Install","Installer","Installer$1","Hourglass","Glass")},"jar")
        data=archive.read("chronon-client.jar")
        with ZipFile(BytesIO(data)) as boot:
            check(boot.testzip() is None and set(boot.namelist())==
                {b.PREFIX+name+".class" for name in ("Bootstrap","Glass",*b.ADAPTERS,*b.MODEL)},"bootstrap")
            for name in boot.namelist():
                code=boot.read(name)
                check(code[:8]==b"\xca\xfe\xba\xbe\x00\x00\x00\x41" and b"accessToken" not in code,"version")
                for adapter in b.ADAPTERS:
                    check(("L"+adapter+";").encode("ascii") not in code,"descriptor")
            check(b"LOADER  /  12" in boot.read(b.PREFIX+"Glass.class")==archive.read(b.PREFIX+"Glass.class"),"glass")
            check(b"0.12.0" in archive.read(b.PREFIX+"Install.class"),"version")
        check(b.base.jar({name:archive.read(name) for name in reversed(archive.namelist())})==file.read_bytes(),"repeat")
    check(b.RELEASE.name in (b.RELEASE.parent/"Install Chronon Demo12.cmd").read_text(encoding="ascii"),"cmd")
    with tempfile.TemporaryDirectory() as t:
        lib=Path(t)/"chronon-client.jar"
        lib.write_bytes(data)
        for path in (b.base.SRC.parent/"tests/WorkshopTest.java",
                     b.legacy.SRC.parent/"tests/DiagnosticsTest.java",b.SRC.parent/"tests/RemoteTest.java"):
            subprocess.run([b.JDK/"bin/java","-cp",lib,path],check=True)
        subprocess.run([b.JDK/"bin/java","-Djava.awt.headless=true","-cp",file,
                        b.base.SRC.parent/"tests/GlassTest.java"],check=True)
    print("Demo 12 package checks passed")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--installer",type=Path,default=b.RELEASE)
    test(p.parse_args().installer)
