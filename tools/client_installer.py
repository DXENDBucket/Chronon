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
RELEASE=ROOT/"dist/chronon-installer-1.21.1-demo10.jar"
PREFIX="dev/chronon/client/"
GAME=Path.home()/".gradle/caches/neoformruntime/artifacts/minecraft_1.21.1_client.jar"
GAME_SHA256="499f6897d1837516680f3114072d8106e11c9adcd933fe5cf051b551089b0c99"
BRIGADIER=Path.home()/".gradle/caches/modules-2/files-2.1/com.mojang/brigadier/1.3.10/d15b53a14cf20fdcaa98f731af5dda654452c010/brigadier-1.3.10.jar"
BRIGADIER_SHA256="c8ee4136e474ac7723ca2b432ec8d1a2bc88ef7d1ec57c314ba9e33cdc83dd75"
ADAPTERS=("ChrononQueue","ChrononOverlay","ChrononKey","ChrononScreen")
MODEL=("Workshop","Workshop$Grid","Workshop$Stock","Workshop$Route")


def relocate(data):
    # Java source referencing Mojang's unnamed types must compile in the unnamed package.
    # Move only our adapters into our own package. Never edit or include game classes.
    def utf(name):
        return b"\x01"+len(name).to_bytes(2,"big")+name.encode("ascii")
    for name in ADAPTERS:
        data=data.replace(utf(name),utf(PREFIX+name))
    return data


def jar(files):
    out=io.BytesIO()
    with ZipFile(out,"w") as z:
        for name,data in sorted(files.items()):
            e=ZipInfo(name)
            e.create_system=3
            e.external_attr=0o100644<<16
            z.writestr(e,data)
    return out.getvalue()


def build(jdk,client=GAME,brigadier=BRIGADIER):
    if hashlib.sha256(client.read_bytes()).hexdigest()!=GAME_SHA256:
        raise ValueError("expected the original Minecraft Java 1.21.1 client")
    if hashlib.sha256(brigadier.read_bytes()).hexdigest()!=BRIGADIER_SHA256:
        raise ValueError("expected Mojang Brigadier 1.3.10 from the vanilla classpath")
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([jdk/"bin/javac","-proc:none","--release","21","-encoding","UTF-8","-g:none",
                        "-cp",os.pathsep.join(map(str,(client,brigadier))),"-d",t,*sorted(SRC.glob("*.java")),
                        *sorted((SRC.parent/"minecraft").glob("*.java"))],check=True)
        classes={PREFIX+p.name:p.read_bytes() for p in (Path(t)/PREFIX).glob("*.class")}
        def selected(names):
            return {PREFIX+k+".class":classes[PREFIX+k+".class"] for k in names}
        adapters={PREFIX+k+".class":relocate((Path(t)/(k+".class")).read_bytes()) for k in ADAPTERS}
        boot=jar(selected(["Bootstrap","Glass",*MODEL])|adapters)
        return jar(selected(["Installer","Installer$1","Install","Hourglass","Glass"])|
                   {"chronon-client.jar":boot,"META-INF/MANIFEST.MF":
                    b"Manifest-Version: 1.0\r\nMain-Class: dev.chronon.client.Installer\r\n\r\n"})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jdk",type=Path,default=Path(os.environ.get("JDK21",os.environ.get("JAVA_HOME",
                                                           "C:/Program Files/Java/jdk-21"))))
    p.add_argument("--client",type=Path,default=GAME)
    p.add_argument("--brigadier",type=Path,default=BRIGADIER)
    p.add_argument("--output",type=Path,default=RELEASE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=build(args.jdk,args.client,args.brigadier)
    if args.check:
        if data!=args.output.read_bytes(): raise ValueError("different installer")
    else:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("xb") as stream: stream.write(data)
    print(hashlib.sha256(data).hexdigest(),args.output)
