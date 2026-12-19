"""Build a reproducible, Minecraft-free 1.21.1 client installer with JDK 21."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile,ZipInfo

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"chronon-loader/client/src"
RELEASE=ROOT/"dist/chronon-installer-1.21.1-demo9.jar"
PREFIX="dev/chronon/client/"


def jar(files):
    out=io.BytesIO()
    with ZipFile(out,"w") as z:
        for name,data in sorted(files.items()):
            e=ZipInfo(name)
            e.create_system=3
            e.external_attr=0o100644<<16
            z.writestr(e,data)
    return out.getvalue()


def build(jdk):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([jdk/"bin/javac","-proc:none","--release","21","-encoding","UTF-8","-g:none",
                        "-d",t,*sorted(SRC.glob("*.java"))],check=True)
        classes={PREFIX+p.name:p.read_bytes() for p in (Path(t)/PREFIX).glob("*.class")}
        boot=jar({name:data for name,data in classes.items() if not name.startswith(PREFIX+"Install")})
        return jar({name:data for name,data in classes.items() if not name.startswith(PREFIX+"Bootstrap")}|
                   {"chronon-client.jar":boot,"META-INF/MANIFEST.MF":
                    b"Manifest-Version: 1.0\r\nMain-Class: dev.chronon.client.Installer\r\n\r\n"})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jdk",type=Path,default=Path(os.environ.get("JDK21",os.environ.get("JAVA_HOME",
                                                           "C:/Program Files/Java/jdk-21"))))
    p.add_argument("--output",type=Path,default=RELEASE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=build(args.jdk)
    if args.check:
        if data!=args.output.read_bytes(): raise ValueError("different installer")
    else:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("xb") as stream: stream.write(data)
    print(hashlib.sha256(data).hexdigest(),args.output)
